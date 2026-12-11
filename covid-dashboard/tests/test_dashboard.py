"""Deterministic small-data regression tests; no internet needed."""
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from server import create_app, geographic_name, normalize_fips


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temporary.name)
        cache = cls.root / "cache"
        cache.mkdir()
        specs = [("09009", "New Haven", "Connecticut", 1000),
                 ("09001", "Fairfield", "Connecticut", 2000),
                 ("09003", "Hartford", "Connecticut", 1000),
                 ("09005", "Litchfield", "Connecticut", 0),
                 ("36001", "Albany", "New York", 1000),
                 ("36003", "Allegany", "New York", 1000)]
        (cache / "counties.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
            {"id": f, "type": "Feature", "properties": {"NAME": n, "LSAD": "County"}, "geometry": {"type": "Polygon", "coordinates": []}}
            for f, n, _, _ in specs]}))
        populations = [{"iso2": "US", "FIPS": f, "Province_State": s, "Population": p} for f, _, s, p in specs]
        populations += [{"iso2": "US", "FIPS": "09", "Province_State": "Connecticut", "Population": 10000},
                        {"iso2": "US", "FIPS": "36", "Province_State": "New York", "Population": 10000}]
        pd.DataFrame(populations).to_csv(cache / "population.csv", index=False)
        rows = []
        total = 0
        for i, day in enumerate(pd.date_range("2020-01-01", periods=60)):
            total += (i % 9) + 1
            for f, n, s, _ in specs:
                if f == "36003" and i >= 40:
                    continue  # No trailing extrapolation for a retired series.
                cases = total * 2 if f == "09001" else total
                if f == "09003":
                    cases = 0  # Constant curves cannot have a Pearson correlation.
                if f == "36003" and i == 20:
                    cases -= 15  # Genuine negative reporting correction.
                rows.append({"date": day.date(), "county": n, "state": s, "fips": f,
                             "cases": cases, "deaths": np.nan if f == "09005" else i})
            rows.append({"date": day.date(), "county": "New York City", "state": "New York",
                         "fips": None, "cases": 1000 + i, "deaths": i})
            rows.append({"date": day.date(), "county": "Unknown", "state": "New York",
                         "fips": "invalid", "cases": 7, "deaths": 0})
        cls.rows = pd.DataFrame(rows)
        cls.rows.to_csv(cache / "us-counties.csv", index=False)
        cls.app = create_app(cls.root)
        cls.client = cls.app.test_client()

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def get(self, url):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200, response.data)
        # Reject non-standard JSON NaN and Infinity tokens.
        return json.loads(response.data, parse_constant=lambda value: self.fail(value))

    def test_fips_validation_and_names(self):
        values = normalize_fips(pd.Series(["9009", "09009", "9009.0", None, "abc", "123456"]))
        self.assertEqual(values[:3].tolist(), ["09009"] * 3)
        self.assertTrue(values[3:].isna().all())
        examples = [("02013", "Aleutians East", "Borough", "Alaska", "Aleutians East Borough"),
                    ("02016", "Aleutians West", "CA", "Alaska", "Aleutians West Census Area"),
                    ("02020", "Anchorage", "Muny", "Alaska", "Anchorage Municipality"),
                    ("02110", "Juneau", "Cty&Bor", "Alaska", "Juneau City and Borough"),
                    ("22071", "Orleans", "Parish", "Louisiana", "Orleans Parish"),
                    ("24510", "Baltimore", "city", "Maryland", "Baltimore City (Independent City)"),
                    ("24005", "Baltimore", "County", "Maryland", "Baltimore County"),
                    ("29510", "St. Louis", "city", "Missouri", "St. Louis (Independent City)"),
                    ("32510", "Carson City", "", "Nevada", "Carson City (Independent City)"),
                    ("51510", "Alexandria", "25", "Virginia", "Alexandria (Independent City)")]
        for fips, name, lsad, state, expected in examples:
            with self.subTest(fips=fips):
                self.assertEqual(geographic_name(fips, {"NAME": name, "LSAD": lsad}, state, name), expected)

    def test_map_inclusive_range_and_alignment(self):
        data = self.get("/api/map?start=2020-01-10&end=2020-01-20&scale=per100k")
        idx = data["locations"].index("09009")
        county = data["counties"][idx]
        rows = self.rows.loc[self.rows.fips.eq("09009")]
        expected = rows.iloc[19].cases - rows.iloc[8].cases
        self.assertEqual(county["count"], expected)
        self.assertEqual(data["z"][idx], expected * 100)
        self.assertIn("New Haven County", data["text"][idx])
        self.assertEqual(len(data["locations"]), len(data["z"]))
        self.assertEqual(len(data["z"]), len(data["text"]))
        one = self.get("/api/map?start=2020-01-10&end=2020-01-10")
        row = next(c for c in one["counties"] if c["fips"] == "09009")
        self.assertEqual(row["count"], rows.iloc[9].cases - rows.iloc[8].cases)

    def test_nyc_retained_in_state_not_county_map(self):
        data = self.get("/api/timeseries/36001?mode=cumulative")
        day = self.rows.date.max()
        expected = self.rows.loc[self.rows.state.eq("New York") & self.rows.date.eq(day), "cases"].sum()
        self.assertEqual(data["state_values"][-1], expected)
        self.assertEqual(len(self.get("/api/map")["locations"]), 6)

    def test_rolling_window_computed_before_date_filter(self):
        data = self.get("/api/timeseries/09009?start=2020-01-20&end=2020-01-20&mode=daily")
        raw = self.rows.loc[self.rows.fips.eq("09009"), "cases"].reset_index(drop=True)
        expected = raw.diff().iloc[13:20].mean()
        self.assertAlmostEqual(data["county_values"][0], expected)

    def test_cumulative_is_not_rebased(self):
        data = self.get("/api/timeseries/09009?start=2020-01-20&end=2020-01-20&mode=cumulative&scale=per100k")
        expected = self.rows.loc[self.rows.fips.eq("09009")].iloc[19].cases * 100
        self.assertEqual(data["county_values"][0], expected)

    def test_missing_population_and_missing_deaths_return_null(self):
        for url in ["/api/map?metric=deaths", "/api/map?scale=per100k"]:
            row = next(c for c in self.get(url)["counties"] if c["fips"] == "09005")
            self.assertIsNone(row["value"])
        data = self.get("/api/timeseries/09005?metric=deaths&scale=per100k")
        self.assertTrue(all(v is None for v in data["county_values"]))
        self.assertEqual(self.get("/api/similar/09005")["matches"], [])

    def test_corrections_and_trailing_missingness(self):
        data = self.get("/api/timeseries/36003?mode=cumulative")
        self.assertTrue(all(v is None for v in data["county_values"][40:]))
        data = self.get("/api/map?start=2020-01-21&end=2020-01-21")
        row = next(c for c in data["counties"] if c["fips"] == "36003")
        self.assertLess(row["count"], 0)

    def test_similarity_ranking_overlap_and_constant_curves(self):
        data = self.get("/api/similar/09009")
        names = [row["fips"] for row in data["matches"]]
        self.assertIn("09001", names)
        self.assertNotIn("09009", names)
        self.assertNotIn("09003", names)
        self.assertNotIn("36003", names)  # Fewer than 80% valid days.
        match = next(row for row in data["matches"] if row["fips"] == "09001")
        self.assertAlmostEqual(match["correlation"], 1)
        self.assertEqual(self.get("/api/similar/09009?start=2020-01-01&end=2020-01-15")["matches"], [])
        self.assertEqual(self.get("/api/similar/09003")["matches"], [])

    def test_input_errors(self):
        for endpoint in ["/api/map?start=bad", "/api/map?start=2020-02-30", "/api/map?metric=cases%27",
                         "/api/map?start=2020-02-01&end=2020-01-01", "/api/map?start=2019-01-01",
                         "/api/map?scale=log", "/api/timeseries/9009", "/api/timeseries/09009?mode=unknown"]:
            with self.subTest(endpoint=endpoint):
                response = self.client.get(endpoint)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.get_json())
        self.assertEqual(self.client.get("/api/timeseries/99999").status_code, 404)

    def test_indexes_and_offline_restart(self):
        with sqlite3.connect(self.root / "covid.db") as conn:
            indexes = {row[1] for row in conn.execute("PRAGMA index_list(observations)")}
            self.assertTrue({"idx_fips_date", "idx_state_date"}.issubset(indexes))
        with patch("server.download", side_effect=AssertionError("Network attempted")), patch("server.build_database", side_effect=AssertionError("Rebuild attempted")):
            self.assertEqual(create_app(self.root).test_client().get("/").status_code, 200)


if __name__ == "__main__":
    unittest.main()
