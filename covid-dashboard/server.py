"""Historical COVID explorer. Run `python server.py`; no network on warm startup."""
from __future__ import annotations

import argparse
from contextlib import closing
from datetime import date, datetime, timezone
from functools import lru_cache
import hashlib
import html
import json
import logging
from pathlib import Path
import re
import sqlite3
import threading

import numpy as np
import pandas as pd
import requests
from flask import Flask, jsonify, render_template, request, send_file
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from werkzeug.exceptions import HTTPException

ROOT = Path(__file__).resolve().parent
SCHEMA_VERSION = 2
SOURCES = {
    "us-counties.csv": "https://raw.githubusercontent.com/nytimes/covid-19-data/master/us-counties.csv",
    "counties.geojson": "https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json",
    "population.csv": "https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/csse_covid_19_data/UID_ISO_FIPS_LookUp_Table.csv",
}
LOG = logging.getLogger(__name__)


def normalize_fips(series):
    """Read as strings first. Accept integer-valued CSV notation, never truncate."""
    values = series.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)
    return values.where(values.str.fullmatch(r"\d{1,5}", na=False)).str.zfill(5)


def geographic_name(fips, properties, state, fallback):
    name = str(properties.get("NAME") or fallback)
    lsad = str(properties.get("LSAD", ""))
    # Plotly's file uses textual abbreviations; support Census numeric codes too.
    lsad = {"Cty&Bor": "03", "Borough": "04", "CA": "05", "County": "06",
            "District": "07", "Muny": "12", "Muno": "13", "Parish": "15",
            "city": "25"}.get(lsad, lsad.zfill(2))
    if fips == "24510":
        return "Baltimore City (Independent City)"
    if fips == "24005":
        return "Baltimore County"
    if fips == "11001":
        return "District of Columbia"
    if lsad == "25" or (state == "Virginia" and int(fips[2:]) >= 500) or fips in {"29510", "32510"}:
        return name.removesuffix(" city") + " (Independent City)"
    suffixes = {"03": "City and Borough", "04": "Borough", "05": "Census Area",
                "06": "County", "07": "District", "12": "Municipality", "13": "Municipio", "15": "Parish"}
    suffix = "Parish" if state == "Louisiana" else suffixes.get(lsad)
    if not suffix:
        # Do not invent a borough/census-area classification when metadata is absent.
        return name if state == "Alaska" else name + " County"
    return name if name.lower().endswith(suffix.lower()) else name + " " + suffix


def download(url, destination):
    """Retries, timeouts, and atomic rename keep interrupted files out of cache."""
    if destination.exists():
        return
    LOG.info("Downloading %s", destination.name)
    temporary = destination.with_suffix(destination.suffix + ".part")
    retry = Retry(total=3, backoff_factor=1, status_forcelist=[429, 500, 502, 503, 504])
    try:
        with requests.Session() as session:
            session.mount("https://", HTTPAdapter(max_retries=retry))
            with session.get(url, stream=True, timeout=(15, 120)) as response:
                response.raise_for_status()
                with temporary.open("wb") as handle:
                    for chunk in response.iter_content(1024 * 1024):
                        handle.write(chunk)
        if not temporary.stat().st_size:
            raise ValueError("Empty download: " + destination.name)
        temporary.replace(destination)
    finally:
        temporary.unlink(missing_ok=True)


def daily_series(frame, calendar):
    """Calendar alignment: zero before first report, carry internal gaps, no trailing extrapolation."""
    indexed = frame.set_index("date")[["cases", "deaths"]].sort_index()
    indexed = indexed.apply(pd.to_numeric, errors="coerce").astype(float)
    result = indexed.reindex(calendar).ffill()
    result.loc[result.index < indexed.index.min(), :] = 0
    result.loc[result.index > indexed.index.max(), :] = np.nan
    return result


def build_database(cache, db_path):
    geo = json.loads((cache / "counties.geojson").read_text())
    features = {str(f["id"]).zfill(5): f["properties"] for f in geo["features"]}
    if not features:
        raise ValueError("GeoJSON has no features")
    pop = pd.read_csv(cache / "population.csv", dtype={"FIPS": str})
    pop = pop.loc[pop.iso2.eq("US")].copy()
    original_fips = pop.FIPS.astype("string").str.replace(r"\.0+$", "", regex=True)
    pop["fips"] = normalize_fips(pop.FIPS)
    pop["Population"] = pd.to_numeric(pop.Population, errors="coerce")
    state_pop = pop.loc[original_fips.str.fullmatch(r"\d{1,2}", na=False) & pop.Population.gt(0)]
    state_pop = state_pop.drop_duplicates("Province_State").set_index("Province_State").Population.to_dict()
    # GeoJSON membership also removes state rows, cruise ships and pseudo-counties.
    pop = pop.loc[pop.fips.isin(features) & pop.Population.gt(0)]
    populations = pop.drop_duplicates("fips").set_index("fips").Population.to_dict()
    LOG.info("Reading and cleaning NYT county history")
    raw = pd.read_csv(cache / "us-counties.csv", dtype={"fips": str})
    required = {"date", "county", "state", "fips", "cases", "deaths"}
    if not required.issubset(raw.columns):
        raise ValueError("NYT CSV missing required columns")
    raw["fips"] = normalize_fips(raw.fips)
    raw["date"] = pd.to_datetime(raw.date, errors="coerce")
    raw = raw.dropna(subset=["date", "county", "state"]).copy()
    for column in ("cases", "deaths"):
        raw[column] = pd.to_numeric(raw[column], errors="coerce")
        raw.loc[~np.isfinite(raw[column]) | raw[column].lt(0), column] = np.nan
    raw = raw.drop_duplicates(["date", "state", "county", "fips"], keep="last")
    # Keep unattributed rows for state sums; only genuine mapped FIPS enter county lookup.
    valid = raw.loc[raw.fips.isin(features)].copy()
    if valid.duplicated(["fips", "date"]).any():
        raise ValueError("Ambiguous duplicate county/date records; inspect source before proceeding")
    calendar = pd.date_range(raw.date.min(), raw.date.max(), freq="D")
    counties = []
    curves = []
    curve_fips = []
    LOG.info("Preparing county labels and normalized daily trajectories")
    for fips, frame in valid.groupby("fips", sort=True):
        last = frame.sort_values("date").iloc[-1]
        population = populations.get(fips)
        counties.append((fips, geographic_name(fips, features[fips], last.state, last.county),
                         last.state, population, frame.date.min().strftime("%Y-%m-%d"),
                         frame.date.max().strftime("%Y-%m-%d")))
        if population:
            cumulative = daily_series(frame, calendar).cases
            daily = cumulative.diff()
            daily.iloc[0] = cumulative.iloc[0]
            # Similarity compares wave shape, with negative revisions clipped only here.
            smooth = daily.clip(lower=0).rolling(7, min_periods=7).mean() * 100000 / population
            curves.append(smooth.to_numpy(dtype=np.float32))
            curve_fips.append(fips)
    states = raw.groupby(["state", "date"])[["cases", "deaths"]].sum(min_count=1).reset_index()
    raw["date"] = raw.date.dt.strftime("%Y-%m-%d")
    states["date"] = states.date.dt.strftime("%Y-%m-%d")
    temporary = db_path.with_suffix(".building")
    temporary.unlink(missing_ok=True)
    try:
        with closing(sqlite3.connect(temporary)) as conn:
            raw.to_sql("observations", conn, index=False, chunksize=10000)
            states.to_sql("state_series", conn, index=False)
            conn.executescript("""
                CREATE INDEX idx_fips_date ON observations(fips, date);
                CREATE INDEX idx_state_date ON observations(state, date);
                CREATE UNIQUE INDEX idx_state_series ON state_series(state, date);
                CREATE TABLE counties (fips TEXT PRIMARY KEY, name TEXT, state TEXT,
                    population REAL, first_date TEXT, last_date TEXT);
                CREATE TABLE states (state TEXT PRIMARY KEY, population REAL);
                CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT);
            """)
            conn.executemany("INSERT INTO counties VALUES (?, ?, ?, ?, ?, ?)", counties)
            conn.executemany("INSERT INTO states VALUES (?, ?)",
                             [(s, state_pop.get(s)) for s in sorted(states.state.unique())])
            provenance = {}
            for name, url in SOURCES.items():
                with (cache / name).open("rb") as source:
                    provenance[name] = {"url": url, "sha256": hashlib.file_digest(source, "sha256").hexdigest()}
            metadata = {
                "schema_version": SCHEMA_VERSION,
                "start_date": calendar[0].strftime("%Y-%m-%d"),
                "end_date": calendar[-1].strftime("%Y-%m-%d"),
                "county_count": len(counties), "observation_count": len(raw),
                "unmapped_rows": int((~raw.fips.isin(features)).sum()),
                "missing_population_count": sum(c[3] is None for c in counties),
                "built_at": datetime.now(timezone.utc).isoformat(),
                "sources": provenance,
            }
            conn.executemany("INSERT INTO metadata VALUES (?, ?)", [(k, json.dumps(v)) for k, v in metadata.items()])
            conn.commit()
            if conn.execute("PRAGMA quick_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
        curve_file = cache / "trajectories.building.npz"
        np.savez_compressed(curve_file, fips=np.array(curve_fips),
                            dates=calendar.strftime("%Y-%m-%d").to_numpy(dtype="U10"),
                            curves=np.stack(curves) if curves else np.empty((0, len(calendar))))
        curve_file.replace(cache / "trajectories.npz")
        temporary.replace(db_path)
        LOG.info("Ready: %s counties, %s observations, %s to %s", len(counties), len(raw), metadata["start_date"], metadata["end_date"])
    finally:
        temporary.unlink(missing_ok=True)


def initialize(root):
    root.mkdir(parents=True, exist_ok=True)
    cache = root / "cache"
    cache.mkdir(exist_ok=True)
    db_path = root / "covid.db"
    if db_path.exists() and (cache / "trajectories.npz").exists() and (cache / "counties.geojson").exists():
        try:
            with closing(sqlite3.connect(db_path)) as conn:
                version = conn.execute("SELECT value FROM metadata WHERE key = ?", ("schema_version",)).fetchone()
            if version and json.loads(version[0]) == SCHEMA_VERSION:
                return db_path
        except (sqlite3.DatabaseError, ValueError):
            LOG.warning("Invalid cache database; rebuilding")
    for name, url in SOURCES.items():
        download(url, cache / name)
    build_database(cache, db_path)
    return db_path


def create_app(data_dir=None):
    root = Path(data_dir) if data_dir is not None else ROOT
    db_path = initialize(root)
    app = Flask(__name__)
    app.json.sort_keys = False
    with closing(sqlite3.connect(db_path)) as conn:
        metadata = {k: json.loads(v) for k, v in conn.execute("SELECT key, value FROM metadata")}

    def query(sql, parameters=()):
        with closing(sqlite3.connect(db_path)) as conn:
            conn.row_factory = sqlite3.Row
            return [dict(row) for row in conn.execute(sql, parameters)]

    county_lookup = {c["fips"]: c for c in query("SELECT * FROM counties ORDER BY state, name")}

    def county_or_error(fips):
        if not re.fullmatch(r"\d{5}", fips):
            raise ValueError("FIPS must contain exactly five digits (for example 09009).")
        if fips not in county_lookup:
            from flask import abort
            abort(404, description="No mapped county history exists for this FIPS.")
        return county_lookup[fips]

    def controls():
        metric = request.args.get("metric", "cases")
        scale = request.args.get("scale", "count")
        mode = request.args.get("mode", "daily")
        start = request.args.get("start", metadata["start_date"])
        end = request.args.get("end", metadata["end_date"])
        if metric not in {"cases", "deaths"} or scale not in {"count", "per100k"} or mode not in {"daily", "cumulative"}:
            raise ValueError("Use metric=cases|deaths, scale=count|per100k and mode=daily|cumulative.")
        for value in (start, end):
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError("Dates must use YYYY-MM-DD.")
            date.fromisoformat(value)
        if not metadata["start_date"] <= start <= end <= metadata["end_date"]:
            raise ValueError("Choose an ordered date range inside the historical coverage.")
        return metric, scale, mode, start, end

    @app.errorhandler(ValueError)
    def invalid(error):
        return jsonify(error=str(error)), 400

    @app.errorhandler(HTTPException)
    def http_error(error):
        if request.path.startswith("/api/"):
            return jsonify(error=error.description), error.code
        return error

    @app.get("/")
    def index():
        return render_template("index.html", metadata=metadata)

    @app.get("/api/meta")
    def meta():
        return jsonify(**metadata, counties=list(county_lookup.values()), default_fips="09009")

    @app.get("/api/geojson")
    def geojson():
        return send_file(root / "cache" / "counties.geojson", mimetype="application/geo+json", max_age=86400)

    @lru_cache(maxsize=32)
    def map_data(metric, scale, start, end):
        # Indexed as-of lookups avoid scanning the millions of observations for each map.
        rows = query("""
            SELECT c.*, e.date AS as_of, e.cases AS end_cases, e.deaths AS end_deaths,
                   b.cases AS base_cases, b.deaths AS base_deaths, b.date AS base_date
            FROM counties c
            LEFT JOIN observations e ON e.fips=c.fips AND e.date=(
                SELECT MAX(date) FROM observations WHERE fips=c.fips AND date<=?)
            LEFT JOIN observations b ON b.fips=c.fips AND b.date=(
                SELECT MAX(date) FROM observations WHERE fips=c.fips AND date<?)
            ORDER BY c.fips
        """, (end, start))
        output = []
        for row in rows:
            end_value = row["end_" + metric]
            baseline = row["base_" + metric] if row["base_date"] else 0
            count = end_value - baseline if end_value is not None and baseline is not None else None
            rate = count / row["population"] * 100000 if count is not None and row["population"] else None
            rate = round(rate, 2) if rate is not None else None
            output.append({"fips": row["fips"], "name": row["name"], "state": row["state"],
                           "count": count, "per100k": rate, "population": row["population"],
                           "value": rate if scale == "per100k" else count, "as_of": row["as_of"]})
        return output

    @app.get("/api/map")
    def county_map():
        metric, scale, _, start, end = controls()
        rows = map_data(metric, scale, start, end)
        labels = []
        for row in rows:
            count = format(row["count"], ",.0f") if row["count"] is not None else "Unavailable"
            rate = format(row["per100k"], ",.2f") if row["per100k"] is not None else "Unavailable"
            labels.append(html.escape(row["name"] + ", " + row["state"]) +
                          "<br>" + metric.title() + ": " + count + "<br>Per 100,000: " + rate +
                          "<br>Last report: " + str(row["as_of"] or "No report in range"))
        return jsonify(metric=metric, scale=scale, start=start, end=end, counties=rows,
                       locations=[r["fips"] for r in rows], z=[r["value"] for r in rows], text=labels)

    @lru_cache(maxsize=128)
    def history(fips):
        county = county_lookup[fips]
        county_frame = pd.DataFrame(query("SELECT date, cases, deaths FROM observations WHERE fips=? ORDER BY date", (fips,)))
        state_frame = pd.DataFrame(query("SELECT date, cases, deaths FROM state_series WHERE state=? ORDER BY date", (county["state"],)))
        calendar = pd.date_range(metadata["start_date"], metadata["end_date"])
        results = []
        for frame in (county_frame, state_frame):
            frame["date"] = pd.to_datetime(frame.date)
            results.append(daily_series(frame, calendar))
        return results

    def finite_list(values):
        return [float(v) if np.isfinite(v) else None for v in values]

    @app.get("/api/timeseries/<fips>")
    def timeseries(fips):
        county = county_or_error(fips)
        metric, scale, mode, start, end = controls()
        state_population = query("SELECT population FROM states WHERE state=?", (county["state"],))[0]["population"]
        series = []
        for frame, population in zip(history(fips), [county["population"], state_population]):
            values = frame[metric].copy()
            if mode == "daily":
                daily = values.diff()
                daily.iloc[0] = values.iloc[0]
                values = daily.rolling(7, min_periods=7).mean()
            if scale == "per100k":
                values = values * 100000 / population if population else values * np.nan
            values = values.loc[start:end]
            series.append(finite_list(values))
        dates = pd.date_range(start, end).strftime("%Y-%m-%d").tolist()
        return jsonify(county=county, state={"name": county["state"], "population": state_population},
                       metric=metric, scale=scale, mode=mode, dates=dates,
                       county_values=series[0], state_values=series[1])

    curve_lock = threading.Lock()
    curve_cache = {}

    def trajectories():
        with curve_lock:
            if not curve_cache:
                with np.load(root / "cache" / "trajectories.npz", allow_pickle=False) as saved:
                    curve_cache.update({key: saved[key] for key in saved.files})
            return curve_cache

    @lru_cache(maxsize=128)
    def similar_data(fips, start, end):
        data = trajectories()
        indices = np.flatnonzero(data["fips"] == fips)
        if not len(indices):
            return [], "Similarity requires a positive county population estimate."
        mask = (data["dates"] >= start) & (data["dates"] <= end)
        values = data["curves"][:, mask].astype(np.float64)
        if values.shape[1] < 30:
            return [], "Choose at least 30 days for trajectory comparison."
        target = values[indices[0]]
        valid = np.isfinite(values) & np.isfinite(target)[None, :]
        n = valid.sum(axis=1)
        x = np.where(valid, target, 0)
        y = np.where(valid, values, 0)
        safe_n = np.maximum(n, 1)
        numerator = (x * y).sum(axis=1) - x.sum(axis=1) * y.sum(axis=1) / safe_n
        variance_x = (x * x).sum(axis=1) - x.sum(axis=1) ** 2 / safe_n
        variance_y = (y * y).sum(axis=1) - y.sum(axis=1) ** 2 / safe_n
        denominator = np.sqrt(np.maximum(variance_x, 0) * np.maximum(variance_y, 0))
        minimum = max(30, int(np.ceil(values.shape[1] * 0.8)))
        eligible = (n >= minimum) & (denominator > 1e-10)
        scores = np.full(len(n), -np.inf)
        scores[eligible] = np.clip(numerator[eligible] / denominator[eligible], -1, 1)
        scores[indices[0]] = -np.inf
        order = np.argsort(-scores, kind="stable")[:5]
        matches = [dict(county_lookup[str(data["fips"][i])], correlation=round(float(scores[i]), 6), overlap_days=int(n[i]))
                   for i in order if np.isfinite(scores[i])]
        return matches, "" if matches else "No varying trajectories with sufficient overlapping days in this range."

    @app.get("/api/similar/<fips>")
    def similar(fips):
        county_or_error(fips)
        _, _, _, start, end = controls()
        matches, message = similar_data(fips, start, end)
        return jsonify(fips=fips, start=start, end=end, matches=matches, message=message,
                       method="Pearson r of aligned 7-day mean daily new cases per 100,000; negative revisions clipped to zero; at least 30 and 80% overlapping days; constant curves excluded. No time lag. Correlation measures shape, not equal burden or causation.")

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--prepare-only", action="store_true", help="Download/build cache, then exit")
    args = parser.parse_args()
    try:
        application = create_app()
    except (requests.RequestException, ValueError, OSError, sqlite3.Error) as error:
        raise SystemExit("Startup failed: " + str(error) + "\nCheck connectivity and cache files; see README recovery instructions.") from error
    if not args.prepare_only:
        application.run(host="127.0.0.1", port=args.port, debug=False)
