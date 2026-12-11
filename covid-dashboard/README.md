# Studio 9 — Flask and Plotly: COVID Atlas

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026

**Author:** Liam Lian (xl758)

This folder contains one integrated Flask and Plotly dashboard for exploring historical COVID-19 county data. It combines a county choropleth, county-versus-state time series, and three extensions: accurate geographic names, population normalization with metric/date controls, and similar-county trajectory analysis.

The default selection is **New Haven County, Connecticut (`09009`)**. The map, time series, and similarity list populate automatically. This is an archive explorer, not a live COVID surveillance service.

## Code and outputs

- [Flask backend and data pipeline](server.py)
- [Dashboard template](templates/index.html), [interactive charts](static/app.js), and [styling](static/style.css)
- [Python dependencies](requirements.txt) and [deterministic regression tests](tests/test_dashboard.py)
- [Count map](screenshots/map.png), [county/state comparison](screenshots/timeseries.png), and [per-capita map](screenshots/rates.png)

## Setup and run

Use **Python 3.11 or later**. From this directory:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python server.py
```

Open **http://127.0.0.1:5000**. On Windows, activate with `.venv\Scripts\activate` instead. If port 5000 is occupied (for example, by macOS AirPlay Receiver):

```bash
python server.py --port 5055
```

The first startup downloads the three public sources and builds the SQLite database and trajectory cache. Allow several minutes depending on network and hardware. The downloaded inputs total approximately 106 MB; the database is approximately 242 MiB, and the trajectory cache approximately 4 MB. Allow at least 1 GB of free disk space for the environment and temporary build files, and several GB of available RAM during ingestion.

Subsequent launches reuse the database and do not download or reread the CSV files. The trajectory matrix loads lazily when similarity is first requested. To prepare the cache without serving a website:

```bash
python server.py --prepare-only
```

Python dependencies are installed locally in `.venv`. Plotly.js **3.1.0** and Bootstrap **5.3.3** are loaded from public CDNs; the browser also requests Plotly geographic topology. Thus cached data startup is offline-capable, but the default frontend still needs internet access. For a fully offline installation, vendor those frontend assets and Plotly's geographic topology locally and update the template/Plotly configuration.

## Dashboard overview

![Full dashboard overview](screenshots/overview.jpg)

The running dashboard brings together metric and date controls, the county choropleth with state borders, New Haven County's comparison with Connecticut, and the five most similar county trajectories. This overview shows cases as total counts over the full historical date range.

## Files

```text
covid-dashboard/
├── server.py                  # Acquisition, cleaning, SQLite, analysis, Flask API
├── templates/
│   └── index.html              # Jinja2 page, Bootstrap cards and controls
├── static/
│   ├── style.css               # Responsive visual design
│   └── app.js                  # API requests, Plotly charts and interaction
├── requirements.txt
├── README.md
├── .gitignore
├── tests/
│   └── test_dashboard.py       # Small deterministic fixtures, no network
├── screenshots/               # Final running-app captures embedded below
├── covid.db                   # Generated; excluded from Git
└── cache/                     # Generated; excluded from Git
    ├── us-counties.csv
    ├── counties.geojson
    ├── population.csv
    └── trajectories.npz
```

## Use the dashboard

1. Select **Cases** or **Deaths**, and **Total counts** or **Per 100,000 population**. Changing either control refreshes the dashboard.
2. Choose a **Start date / End date**, then **Apply filters**. Dates are inclusive, must be ordered, and must fall within the source coverage. Reset restores the full date range, cases, raw counts, and daily mode while preserving the selected county.
3. Hover over the map for the geographic unit name, state, raw count, per-100k rate, and last reporting date. Click a county to update the comparison and similarity list. A teal boundary marks the selection.
4. Alternatively, use **Find a county** to select a suggestion or enter a five-digit FIPS. This provides a keyboard-accessible alternative to map clicks.
5. Switch the line chart between **Daily new · 7-day average** and **Cumulative totals**. The county uses the left axis; its state uses the right axis.
6. Click a county in **Top 5 most similar counties** to inspect it. Plotly's toolbar supports zoom, reset, and PNG export.

The summary strip's mapped total sums available raw county counts, even when colors show per-100k rates. It is **not a national total**: unmatched geographic units and NYC's combined jurisdiction are omitted. “Counties with values” counts non-null map values for the chosen metric/scale, which can include territories outside the map projection.

## Sources, provenance, and historical coverage

| Source | Purpose | Download |
| --- | --- | --- |
| The New York Times | Cumulative county cases and deaths by report date | [us-counties.csv](https://raw.githubusercontent.com/nytimes/covid-19-data/master/us-counties.csv) |
| Plotly datasets | Historical county boundaries and `NAME` / `LSAD` attributes | [County GeoJSON](https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json) |
| Johns Hopkins CSSE | County and state population estimates, drawing on Census and other source metadata | [UID / ISO / FIPS lookup](https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/csse_covid_19_data/UID_ISO_FIPS_LookUp_Table.csv) |

The requested `us-counties.csv`, verified in this implementation, covers **2020-01-21 through 2022-05-13**, containing **2,502,832** cleaned observations and **3,209** matched county histories. Later NYTimes county data are distributed separately; this app deliberately uses the exact file requested. The UI reads coverage from the actual ingested data rather than assuming the archive ends in 2023 or is current.

The first build records source URLs, SHA-256 digests, build time, coverage, row counts, unmatched-row count, and missing-population count in SQLite's `metadata` table and exposes them through `/api/meta`. This snapshot has **30,268 unmatched observation rows** and **78 mapped geographic units without an eligible population estimate**. These are observation-row and geographic-unit counts, respectively.

Credit **The New York Times** when reusing its data; consult the [NYTimes repository's data-use terms and methodology](https://github.com/nytimes/covid-19-data). Also credit the [Plotly dataset repository](https://github.com/plotly/datasets), [Johns Hopkins CSSE](https://github.com/CSSEGISandData/COVID-19), and [US Census Bureau](https://www.census.gov/). These credits are visible in the app footer.

## Data pipeline and safeguards

### Acquisition and storage

Downloads use `requests` with connection/read timeouts and retries for transient failures. Each download is written to a `.part` file and atomically renamed when complete. Existing cached sources are reused. Schema errors fail startup with an actionable error instead of silently serving an incomplete database.

`covid.db` is built under a temporary name, checked with SQLite `PRAGMA quick_check`, and promoted only after ingestion and the trajectory cache succeed. A schema-version change triggers a rebuild from cached sources. Run the first preparation once before starting concurrent application workers; initialization is intended for a single local process, not simultaneous cold-start workers.

Tables:

- `observations`: cleaned county/jurisdiction source records, including null/unmapped FIPS for state aggregation. Indexed by **`(fips, date)`** and **`(state, date)`**.
- `counties`: GeoJSON-matched FIPS, geographic name, state, population, first report, and last report.
- `state_series`: daily sums of all source jurisdictions within each state. Indexed by `(state, date)`.
- `states`: state population denominators from state-level rows in the same population lookup.
- `metadata`: build information and source fingerprints.

All request-dependent SQL uses **`?` placeholders**. Metric names are validated and selected in Python; they are never interpolated into SQL. API requests use separate, short-lived SQLite connections. Bounded in-memory caches accelerate repeated map, history, and similarity requests.

### FIPS, missing values, and geographic joins

Both CSVs explicitly read FIPS as strings: `dtype={'fips': str}` and `dtype={'FIPS': str}`. The normalizer strips whitespace and a purely zero decimal suffix, rejects nonnumeric or overlength identifiers, and applies `.str.zfill(5)`. Thus `9009`, `9009.0`, and `09009` all become `09009`; missing codes remain missing.

The population lookup is restricted to `iso2 == 'US'`, positive population estimates, and normalized five-digit FIPS that actually exist in the GeoJSON. State population rows are handled separately before county matching; pseudo-counties and ships cannot become mapped counties. Rates with unavailable denominators are `null`, not zero.

Invalid dates or missing state/jurisdiction names are excluded. Counts are converted to numbers; negative cumulative values and nonfinite values are treated as missing. Exact jurisdiction/date duplicates keep the last record. Conflicting county/FIPS/date duplicates stop ingestion for inspection rather than double-counting. Daily decreases in otherwise valid cumulative totals are retained as revisions.

**NYC is never assigned a fabricated FIPS or divided across boroughs.** Its aggregate record and other unmapped/unknown jurisdictions remain in state totals. Only real GeoJSON-matched counties enter the map and similarity candidates. All unavailable JSON values are serialized as `null`; no `NaN` or infinity is emitted.

## Three implemented extensions

### 1. Accurate geographic-unit names

`geographic_name()` reads GeoJSON `NAME` and `LSAD`, supporting both textual abbreviations in Plotly's file and numeric Census codes. It correctly labels:

- Louisiana **parishes**.
- Alaska **boroughs**, **census areas**, **municipalities**, and **city and borough** units.
- Independent cities in Virginia, **St. Louis, Missouri**, and **Carson City, Nevada**.
- **Baltimore City (`24510`)** as an independent city, separately from **Baltimore County (`24005`)**.
- The District of Columbia and Puerto Rico's municipios where represented.

Names follow the historical boundary file, not present-day administrative geography. New or retired geographic units without a matching boundary are not forced onto an incorrect polygon. Unknown Alaska classifications retain their source name rather than inventing a suffix.

### 2. Metric controls, population normalization, and date filters

For a county's cumulative total `C`, an inclusive map window `[start, end]` uses:

```text
map_count = last C on or before end − last C strictly before start
map_rate  = map_count / population × 100,000
```

If no earlier report exists, the baseline is zero. If there is no observation on or before the end date, the map value is unavailable. An old last observation can be carried into an as-of map total; its date is disclosed in the hover label. Counts may be negative when retrospective corrections exceed additions. Missing endpoint values remain unavailable.

This is **net change in reported cumulative totals**, not an exact reconstruction of infection onset or deaths occurring within the period. It avoids the incorrect practice of summing cumulative values across days.

Time series are aligned to calendar dates. Before the first report, counts are assumed zero. Internal gaps carry the last cumulative observation forward, implying zero additions until the next report; values after the last observation remain missing. Daily values are first differences, and the chart uses a trailing seven-calendar-day mean with seven observations required. The first cumulative observation is differenced from zero. Smoothing happens **before** date filtering, so changing the window does not reset the rolling calculation. Cumulative mode shows original lifetime totals, not a rebased range total.

State curves sum every reported NYTimes jurisdiction for each date, including NYC and unknown-location records. They are county-derived state totals, not an independently downloaded `us-states.csv`. Missing jurisdiction reports or changes in geographic attribution can affect those sums. County and state rates use their respective fixed population denominators from the lookup. Those denominators are historical estimates, not annual or age-adjusted populations.

### 3. Similar county trajectory analysis

Similarity always uses **daily new cases per 100,000**, independently of the chart's cases/deaths, scale, and daily/cumulative controls. It follows the selected date range.

1. Align cumulative county cases to the same daily calendar.
2. Difference consecutive days; clip negative revisions to zero for this analysis only.
3. Normalize by county population and take a trailing seven-day mean.
4. Compare the selected county with every eligible county using Pearson correlation at **zero time lag** on common finite dates.
5. Require at least **30 overlapping days** and **80% of the selected window**. Exclude the selected county, unavailable populations, and constant/near-zero-variance curves.
6. Sort correlations in descending order and return up to five matches. Ties follow stable FIPS order. Return an explanatory empty state when no comparison is eligible.

For two paired curves `x` and `y`:

```text
r = Σ[(x − mean(x))(y − mean(y))]
    / sqrt(Σ[(x − mean(x))²] × Σ[(y − mean(y))²])
```

Pearson correlation measures similarity of **timing and shape**, not equal magnitude, risk, causal influence, or statistical significance. Multiplying each curve by a fixed positive population scaling factor does not change Pearson correlation; normalization makes the curve units meaningful but does not itself alter this ranking. Smoothing reduces weekday reporting noise, while synchronized administrative reporting can still create high correlations. No lag search is performed. Shared early zero periods, population vintage, changed testing practices, and clipping revisions can affect results. These are descriptive rankings with no multiple-testing or inferential claims.

The prepared float32 trajectory matrix is compressed on disk; calculations use float64 and vectorized paired sums, using `O(counties × selected days)` arithmetic plus `O(counties × log(counties))` sorting for the final ranking. The first similarity request also decompresses the full cached matrix; subsequent requests reuse it. The backend returns only the top-five summaries.

## Key implementation

The following excerpts come from [server.py](server.py); they are shown in their function context rather than as standalone scripts. `normalize_fips()` preserves leading zeros while rejecting invalid identifiers:

```python
values = series.astype("string").str.strip().str.replace(r"\.0+$", "", regex=True)
return values.where(values.str.fullmatch(r"\d{1,5}", na=False)).str.zfill(5)
```

Inside `timeseries()`, `frame` is the calendar-aligned cumulative county or state history. The daily branch smooths before the requested date window is applied:

```python
values = frame[metric].copy()
if mode == "daily":
    daily = values.diff()
    daily.iloc[0] = values.iloc[0]
    values = daily.rolling(7, min_periods=7).mean()
if scale == "per100k":
    values = values * 100000 / population if population else values * np.nan
values = values.loc[start:end]
series.append(finite_list(values))
```

Inside `similar_data()`, paired finite observations determine `n`, the Pearson numerator, and the denominator. Eligibility and ranking then use:

```python
minimum = max(30, int(np.ceil(values.shape[1] * 0.8)))
eligible = (n >= minimum) & (denominator > 1e-10)
scores = np.full(len(n), -np.inf)
scores[eligible] = np.clip(numerator[eligible] / denominator[eligible], -1, 1)
scores[indices[0]] = -np.inf
order = np.argsort(-scores, kind="stable")[:5]
```

## Visualization and interaction design

- **County choropleth:** `type: 'choropleth'`, `locationmode: 'geojson-id'`, and `geo.scope: 'usa'`. FIPS `locations`, numeric `z`, and hover `text` are generated from the same ordered rows. The map uses **Plasma**, with gray land for unavailable values. **Raw counts use logarithmic color mapping.** Only the frontend color values are transformed using `log10(1 + value / s)`; the added 1 allows zero. Raw counts use `s = 1,000`, allocating about 87% of the spectrum to 0–1,000,000 at the full-history maximum of roughly 2.9 million. This broadens the count emphasis while revealing differences among smaller counties. The legend is labeled in original counts or rates, includes a 1M reference when applicable, and explicitly says “Log scale.” Hover values, summary totals, API data, time series, and similarity calculations retain their original meanings. For windows containing negative reporting corrections, the transform is `sign(value) × log10(1 + abs(value) / s)`, labeled “Signed log,” so negative values are preserved. The scale adapts to the chosen metric and date range; colors across different filter settings are not fixed absolute comparisons. Plasma avoids a red/green distinction and supplies a sequential lightness progression.
- **Per-100k colors:** Population-normalized rates use a **linear scale starting at zero**, with integer tick steps chosen from 1, 2, or 5 times a power of ten (minimum step 1). The upper limit rounds the current distribution’s interpolated 98th percentile upward to a step boundary. Full-history cases therefore show 0, 10,000, 20,000, 30,000, and ≥40,000; deaths use 0, 200, 400, 600, and ≥800. High outliers share the top color, explicitly marked with ≥. Negative reporting revisions share the zero color and are disclosed in a conditional map note. Original values remain unchanged in the API and hover labels. Limits adapt to metric/date filters, so colors across selections do not imply the same numeric rate. Empty/all-nonpositive selections use a 0–1 fallback.
- **State borders:** A transparent `USA-states` choropleth overlays white 1.3-pixel state outlines above the county colors, contrasting with the fine 0.15-pixel county lines. The overlay skips hover interactions so county tooltips and selection remain available.
- **Dual y-axes:** County counts can be much smaller than state counts. Separate axes keep both waves visible, with purple solid county lines and brown dashed state lines, matching axis labels. The chart explicitly warns that heights cannot be compared across the two independently scaled axes. This remains true in per-100k mode.
- **Layout:** A restrained light background, white Bootstrap cards, typographic hierarchy, and numbered analysis panels keep filters, overview, and local detail in a clear order. The state and county are named, and unit labels change with controls.
- **Responsive behavior:** Cards stack on narrow screens; Plotly resizes; county search provides a keyboard alternative; labels and status/error messages remain visible. Plotly itself is not a complete screen-reader data table.
- **Asynchronous updates:** The page loads first, then fetches compact JSON. Old requests are canceled and version-checked; Plotly renders are serialized so stale requests do not overwrite a newer county selection. Each panel has loading, empty, and failure states.

## JSON API

All endpoints use `GET`. Invalid parameters return HTTP **400** with `{"error": "…"}`. Malformed FIPS returns 400; syntactically valid but unavailable county codes return **404**. Missing numeric data are JSON `null`.

Common controls for map/history/similarity:

| Parameter | Values | Default |
| --- | --- | --- |
| `metric` | `cases`, `deaths` | `cases` |
| `scale` | `count`, `per100k` | `count` |
| `mode` | `daily`, `cumulative` | `daily` |
| `start`, `end` | `YYYY-MM-DD`, inclusive within coverage | Full available range |

`/api/map` ignores valid `mode` values. `/api/similar` validates common controls but always analyzes case rates; only `start` and `end` affect that analysis.

| Route | Response |
| --- | --- |
| `/api/meta` | Coverage, counts, provenance, `default_fips`, and `counties` lookup |
| `/api/geojson` | Cached GeoJSON FeatureCollection with HTTP conditional caching |
| `/api/map` | Controls, aligned `locations`, `z`, `text`, and county records (`fips`, `name`, `state`, `count`, `per100k`, `population`, `value`, `as_of`) |
| `/api/timeseries/<fips>` | County/state metadata, controls, and aligned `dates`, `county_values`, `state_values` arrays |
| `/api/similar/<fips>` | Selected FIPS/range, `method`, `message`, and `matches` containing county metadata, `correlation`, and `overlap_days` |

Examples:

```bash
curl 'http://127.0.0.1:5000/api/meta'
curl 'http://127.0.0.1:5000/api/map?metric=deaths&scale=per100k&start=2021-01-01&end=2021-12-31'
curl 'http://127.0.0.1:5000/api/timeseries/09009?metric=cases&mode=daily'
curl 'http://127.0.0.1:5000/api/similar/09009?start=2021-01-01&end=2021-12-31'
```

Illustrative structure of a shortened time-series response (values omitted intentionally):

```json
{
  "county": {"fips": "09009", "name": "New Haven County", "state": "Connecticut", "population": 854757},
  "state": {"name": "Connecticut", "population": 3565287},
  "metric": "cases",
  "scale": "count",
  "mode": "daily",
  "dates": ["2020-01-21"],
  "county_values": [null],
  "state_values": [null]
}
```

## Validation and recovery

Run the deterministic regression suite:

```bash
python -m unittest discover -s tests -v
```

Tests cover FIPS normalization, geographic naming, inclusive and single-day map ranges, array alignment, per-capita conversion, NYC inclusion in state totals, cumulative-mode semantics, smoothing before filtering, missing populations/deaths, correction values, retired series, correlation ranking, short/constant curves, bad inputs, required indexes, and cached startup without network or rebuilding.

Validation on December 10, 2026: all **10 deterministic tests passed**, and JavaScript syntax checking passed. Full-source checks during development matched New Haven's 2021 date-range cases/deaths to the downloaded CSV, New York's state total to the sum including NYC, and the five similarity scores to `numpy.corrcoef`. Browser checks verified actual county hover/clicks, county search, metric/scale/date/mode changes, similarity links, Reset, and desktop/mobile layouts. Final screenshot capture used the maintained app with no JavaScript page errors. These are code and display checks, not independent validation of the source's epidemiological accuracy.

If a download fails, rerun the command; complete cached downloads are kept. If a cached source is corrupt, stop the server, remove **only that file** from `cache/` plus the generated `covid.db`, and rerun. To rebuild cleaned outputs from the same raw sources, stop the server, remove `covid.db`, then run `python server.py --prepare-only`. To fetch a fresh snapshot of all sources, stop the server and remove the generated `cache/` directory and `covid.db`; the next run downloads them again. Do not delete source code or unrelated course data. Sources track upstream `master`, so a fresh download can differ; compare the stored SHA-256 digests.

This local server binds to `127.0.0.1` with debugging disabled. For a hosted deployment, prepare the database first and use a production WSGI server with the `server:create_app()` application factory. The included development server is for local use.

At approximately 2× data size, chunked CSV ingestion and incremental state aggregation would lower peak memory. At 10×, store daily increments or partitioned columnar data for larger scans, and move correlation computation to background jobs or precomputed window-specific results. A production refresh pipeline should publish a versioned database and trajectory artifact together, with worker coordination and health checks. The current bounded caches and SQLite indexes are sufficient for this local historical snapshot, but are not a distributed ingestion service.

## Dashboard screenshots and observations

These are actual captures of the running app with the final state borders and color scales, using the full source range **2020-01-21–2022-05-13**.

### Choropleth overview

![Choropleth Overview](screenshots/map.png)

The count map uses logarithmic colors to reveal differences among smaller counties while retaining the full range. The hover shows Autauga County, Alabama, with its raw case count, per-100k rate, and last report date. White state outlines remain visible above the county fills. Hover values are not logarithmically transformed.

### County versus state time series

![County vs State Time Series](screenshots/timeseries.png)

New Haven County's daily new cases (purple, left axis) and Connecticut's daily new cases (dashed brown, right axis) use seven-day averages. Both show a prominent January 2022 wave. Different axis scales mean equal visual heights do not imply equal case counts. The adjacent list ranks counties by the shape of their case curves.

The full-range similarity results for New Haven are:

| Rank | County | State | Pearson r | Overlap (days) |
| ---: | --- | --- | ---: | ---: |
| 1 | Fairfield County | Connecticut | 0.987924 | 838 |
| 2 | Hartford County | Connecticut | 0.980855 | 838 |
| 3 | Litchfield County | Connecticut | 0.975343 | 838 |
| 4 | Suffolk County | Massachusetts | 0.969794 | 838 |
| 5 | Middlesex County | Massachusetts | 0.969734 | 838 |

The UI rounds these scores to three decimals; this table preserves the API's six-decimal results. The ranking measures contemporaneous shape, not equal case burden or causation.

### Population-normalized map

![Cases per 100,000 with a zero-based integer legend](screenshots/rates.png)

The rate map uses a linear scale with integer ticks beginning at zero. In this full-range view, ticks are 0, 10,000, 20,000, 30,000, and ≥40,000 per 100,000 people. Values above the upper limit share the highest color; actual values remain available on hover. The main county-rate distribution is more distinguishable than under the earlier logarithmic rate scale.

## Code evolution and design choices

I requested a Flask backend with pandas ingestion, SQLite storage, and Plotly.js/Bootstrap presentation. The assignment already required a county map and a county/state comparison; I specified geographic naming, population/date controls, and trajectory similarity as the three extensions. Codex implemented the pipeline and interface from that specification. Local caching and indexed SQLite queries keep repeated exploration responsive, while preserving the downloaded sources for reproducible rebuilding. Missing FIPS records remain in state totals, because assigning NYC's combined record to an individual borough would create an unsupported geographic allocation.

After inspecting the dashboard, I found that the initial linear count scale left most counties nearly the same color. I requested logarithmic colors, first emphasizing 0–500,000 and then broadening the emphasis to 0–1,000,000. The final count transform uses a 1,000-report softening constant and retains original values in hover labels. I also requested visible state borders. For per-100k rates, I observed the opposite display problem: the logarithm compressed most counties into similar yellow shades. Codex proposed a percentile-limited linear scale; I then requested integer labels starting at zero. The final rate scale starts at zero and rounds the 98th-percentile upper limit upward to a readable step. This improves readability but saturates the highest values, which the legend and map note disclose.

I asked how Pearson correlation defines similarity and whether it assumes a county's trend is linear over time. The relevant relationship is between the two counties' values on matching dates: the curves may have multiple waves while remaining strongly correlated. I also asked for counties whose reported trends differed from their states. The resulting exploration identified Chattahoochee County, Georgia, and Trousdale County, Tennessee, as examples with different peak timing. This discussion helped distinguish timing/shape from absolute magnitude; it did not establish a cause for those differences. Dual axes make county and state curves visible together, but they require explicit labels because their heights are not directly comparable.

## AI assistance

I used **OpenAI Codex** to generate and refine the Python backend, frontend, tests, and README. I supplied the requested architecture, data sources, features, and extensions, then reviewed the rendered dashboard and requested the count-scale changes, state boundaries, improved per-capita contrast, and zero-based integer legend. Codex explained Pearson correlation, performed the county/state trend exploration, and implemented the revisions. The automated tests, full-data checks, and browser verification reported above were run by Codex; I do not present them as independent manual checks I performed. The implementation and interpretation remain my responsibility to understand and defend.
