# Studio 9 — Flask and Plotly: COVID Atlas

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026
**Author:** Liam Lian (xl758)

This folder contains one Flask and Plotly dashboard for exploring historical COVID-19 county data. The default selection is **New Haven County, Connecticut (`09009`)**. This is an archive explorer, not a live surveillance service.

## Setup and outputs

The maintained components are [server.py](server.py), [templates/index.html](templates/index.html), [static/app.js](static/app.js), [static/style.css](static/style.css), and [tests/test_dashboard.py](tests/test_dashboard.py). Install [requirements.txt](requirements.txt), run `python server.py`, and open `http://127.0.0.1:5000`; `python server.py --prepare-only` builds the cached data without serving the page. The first build downloads public sources and creates SQLite/cache files; later launches reuse them.

## Dashboard overview

![Full dashboard overview](screenshots/overview.jpg)

**What it shows:** The running dashboard with metric/date controls, county choropleth, New Haven–Connecticut comparison, and five similar county trajectories.

**Why it matters:** It shows how the map, time series, and similarity extension work together over the historical archive.

**Result.** The dashboard combines county geography, county/state time series, metric and date controls, and trajectory similarity in one interface.

**Evidence.** The default county is `09009`; the map, history, and similarity list populate automatically.

**Explanation.** The page loads compact JSON asynchronously; county search provides a keyboard alternative to map clicks, and panels expose loading, empty, and failure states.

**Limitations.** The app is not live surveillance. Plotly.js 3.1.0, Bootstrap 5.3.3, and Plotly geographic topology load from public CDNs, so the cached backend can start offline while the default frontend still needs those assets.

## Historical sources and coverage

**Result.** The requested NYTimes county archive covers **2020-01-21 through 2022-05-13**. The cleaned snapshot contains **2,502,832 observations** and **3,209 matched county histories**.

**Evidence.** Sources are: [NYTimes county cases/deaths](https://raw.githubusercontent.com/nytimes/covid-19-data/master/us-counties.csv), [Plotly county GeoJSON](https://raw.githubusercontent.com/plotly/datasets/master/geojson-counties-fips.json), and [Johns Hopkins CSSE population/FIPS lookup](https://raw.githubusercontent.com/CSSEGISandData/COVID-19/master/csse_covid_19_data/UID_ISO_FIPS_LookUp_Table.csv). The SQLite `metadata` table records source URLs, SHA-256 digests, build time, coverage, row counts, unmatched rows, and missing populations.

**Explanation.** The dashboard deliberately uses the requested historical file rather than later NYTimes data. The UI reads coverage from the ingested data rather than assuming a current or 2023 endpoint.

**Limitations.** The snapshot has **30,268 unmatched observation rows** and **78 mapped geographic units without an eligible population estimate**. These are observation-row and geographic-unit counts, respectively. Reusing the data requires credit to NYTimes, Plotly, Johns Hopkins CSSE, and the U.S. Census Bureau.

## Data pipeline and safeguards

**Result.** Downloads use timeouts, transient-failure retries, `.part` files, atomic renames, cached-source reuse, schema checks, and SQLite `PRAGMA quick_check` before a database is promoted. A schema-version change triggers a rebuild.

**Evidence.** The database separates `observations`, `counties`, `state_series`, `states`, and `metadata`; indexes cover `(fips, date)` and `(state, date)`. SQL uses `?` placeholders, metric names are validated in Python, and API requests use short-lived SQLite connections.

**Explanation.** Building `covid.db` under a temporary name prevents an incomplete ingestion from replacing a usable database. The first preparation is intended for one local process rather than simultaneous cold starts; bounded caches accelerate repeated map, history, and similarity requests.

**Limitations.** Cache reuse preserves the saved snapshot but does not make it current. A fresh build can differ because the source repositories track upstream `master`; stored digests are needed for comparison.

### FIPS, missing values, and NYC

**Result.** FIPS values are normalized as strings, leading zeros are preserved, and missing denominators produce JSON `null` rather than zero. **NYC is never assigned a fabricated FIPS or divided across boroughs.**

**Evidence.** `9009`, `9009.0`, and `09009` normalize to `09009`; invalid dates, missing state/jurisdiction names, negative cumulative values, nonfinite values, and invalid identifiers are handled explicitly. Exact jurisdiction/date duplicates keep the last record, while conflicting county/FIPS/date duplicates stop ingestion.

**Explanation.** State totals retain NYC aggregate and other unmapped/unknown jurisdictions, while only real GeoJSON-matched counties enter the map and similarity candidates. Daily decreases in otherwise valid cumulative totals remain as revisions.

**Limitations.** Names follow the historical boundary file; geographic units without a matching boundary are not forced onto an incorrect polygon.

## Implemented extensions

### 1. Accurate geographic-unit names

**Result.** The dashboard uses GeoJSON `NAME` and `LSAD` attributes to label historical units, including Louisiana parishes; Alaska boroughs, census areas, municipalities, and city-and-borough units; Virginia independent cities; St. Louis, Missouri; Carson City, Nevada; Baltimore City (`24510`) separately from Baltimore County (`24005`); the District of Columbia; and Puerto Rico municipios where represented.

**Evidence.** `geographic_name()` supports textual abbreviations and numeric Census codes in the boundary file.

**Explanation.** Using the boundary file's own classification avoids inventing suffixes or forcing current administrative geography onto historical polygons.

**Limitations.** New or retired units without a matching boundary remain unavailable rather than being assigned an unsupported polygon.

### 2. Metric controls, population normalization, and date filters

**Result.** An inclusive map window `[start, end]` computes `last cumulative value on or before end − last value strictly before start`; per-100k values divide that net change by population and multiply by 100,000.

**Evidence.** The UI supports cases/deaths, count/per 100,000, daily/cumulative mode, and inclusive ordered dates within source coverage. Missing endpoint values remain unavailable; an old last observation may be carried into an as-of map total with its date disclosed.

**Explanation.** This is net change in reported cumulative totals, not a sum of cumulative values and not an exact reconstruction of infection onset or deaths during the window. Time series align to calendar dates, carry internal cumulative gaps forward, require seven observations for the trailing seven-calendar-day mean, and smooth before date filtering.

**Limitations.** Daily decreases, missing reports, geographic reattribution, and historical population denominators affect interpretation. State curves sum all reported NYTimes jurisdictions, including NYC and unknown-location records; county and state rates use separate historical denominators.

### 3. Similar-county trajectory analysis

**Result.** Similarity always analyzes daily new cases per 100,000 over the selected date range, requiring at least **30 overlapping days** and **80% of the selected window**, then returning up to five descending Pearson correlations.

**Evidence.** The pipeline calendar-aligns cumulative county cases, differences consecutive days, clips negative revisions to zero for this analysis only, applies a trailing seven-day mean, compares finite paired dates at zero lag, excludes the selected county and ineligible populations, and uses stable FIPS order for ties.

**Explanation.** Pearson correlation measures contemporaneous **shape and timing**, not equal magnitude, risk, causation, or statistical significance. Positive rescaling does not change Pearson correlation; smoothing reduces weekday reporting noise but synchronized administrative reporting can still raise correlations.

**Limitations.** No lag search or inferential multiple-testing analysis is performed. Shared early zeros, population vintage, testing changes, and clipped revisions can affect descriptive rankings. The compressed float32 trajectory matrix is calculated in float64; the first similarity request loads it and later requests reuse it.

## Visualization and interaction design

**Result.** The interface uses a county choropleth, county/state dual-axis history, responsive cards, asynchronous updates, and metric-aware color scales.

**Evidence.** Count maps use Plasma with a signed or unsigned logarithmic frontend transform; per-100k maps use a zero-based linear scale with integer ticks. A transparent state-border overlay sits above county fills; county and state lines use separate labeled axes; stale requests are canceled and version-checked.

**Explanation.** Log counts reveal smaller-county differences across a full-history maximum of roughly 2.9 million while preserving original hover/API values. Linear per-100k colors avoid compressing the rate distribution; the upper limit rounds the interpolated 98th percentile to a 1, 2, or 5 step, with ≥ marking saturation. Separate axes keep both county and state waves visible.

**Limitations.** Colors adapt to metric/date filters and are not fixed absolute comparisons across selections. Dual-axis heights are not directly comparable. Plotly is not a complete screen-reader data table, and negative revisions may share the zero rate color while being disclosed in the map note.

## JSON API

**Result.** All endpoints use `GET`; invalid parameters return HTTP **400**, unavailable but syntactically valid county codes return **404**, and missing numeric data serialize as JSON `null`.

| Route | Purpose |
| --- | --- |
| `/api/meta` | Coverage, counts, provenance, `default_fips`, and county lookup |
| `/api/geojson` | Cached GeoJSON FeatureCollection with conditional caching |
| `/api/map` | Selected controls, map values, county metadata, and `as_of` dates |
| `/api/timeseries/<fips>` | Aligned county/state dates and values |
| `/api/similar/<fips>` | Selected range, method/message, matches, correlations, and overlap days |

**Evidence.** Common controls are `metric`, `scale`, `mode`, `start`, and `end`; `/api/similar` always analyzes case rates and uses only `start` and `end` for the similarity window.

**Explanation.** The API keeps raw values, rates, dates, and similarity summaries separate so the frontend can update each panel without reloading the page.

**Limitations.** The endpoints expose this historical snapshot and its cached artifacts; they do not turn the app into a live surveillance service.

## Validation and recovery

**Result.** On **December 10, 2026**, all **10 deterministic tests passed**, JavaScript syntax checking passed, and browser checks verified county hover/click, search, metric/scale/date/mode changes, similarity links, Reset, desktop/mobile layouts, and final screenshots without JavaScript page errors.

**Evidence.** Tests cover FIPS normalization, geographic naming, inclusive and single-day ranges, array alignment, per-capita conversion, NYC inclusion in state totals, cumulative semantics, smoothing before filtering, missing populations/deaths, correction values, retired series, correlation ranking, short/constant curves, bad inputs, indexes, and cached startup without network or rebuilding. Full-source checks matched New Haven's 2021 cases/deaths to the downloaded CSV, New York's state total including NYC, and the five similarity scores to `numpy.corrcoef`.

**Explanation.** The checks validate code paths, saved-data alignment, and rendered interactions for the implemented snapshot.

**Limitations.** They are not independent validation of the source's epidemiological accuracy. Recovery is local: rerun failed downloads, remove only a corrupt cached source plus generated `covid.db`, or remove the generated `cache/` and `covid.db` for a fresh snapshot. The development server binds to `127.0.0.1` with debugging disabled; hosted deployment requires a production WSGI server.

## Dashboard screenshots and observations

These captures use the full source range **2020-01-21–2022-05-13**.

### Choropleth overview

![Choropleth Overview](screenshots/map.png)

**What it shows:** The full-range count map with logarithmic colors, white state outlines, and an Autauga County hover containing raw count, per-100k rate, and last report date.

**Why it matters:** It demonstrates the geographic overview while showing that hover values remain in original units rather than transformed color values.

### County versus state time series

![County vs State Time Series](screenshots/timeseries.png)

**What it shows:** New Haven County daily new cases on the purple left axis and Connecticut daily new cases on the dashed brown right axis, both using seven-day averages; both show a prominent January 2022 wave.

**Why it matters:** The dual-axis view compares timing while making the scale difference explicit.

The full-range New Haven similarity results are:

| Rank | County | State | Pearson r | Overlap (days) |
| ---: | --- | --- | ---: | ---: |
| 1 | Fairfield County | Connecticut | 0.987924 | 838 |
| 2 | Hartford County | Connecticut | 0.980855 | 838 |
| 3 | Litchfield County | Connecticut | 0.975343 | 838 |
| 4 | Suffolk County | Massachusetts | 0.969794 | 838 |
| 5 | Middlesex County | Massachusetts | 0.969734 | 838 |

**Result.** Fairfield County is the top match with **Pearson r = 0.987924** over **838 days**.

**Evidence.** The API returns six-decimal scores; the UI rounds them to three decimals.

**Explanation.** The ranking measures contemporaneous curve shape, not equal case burden or causation.

**Limitations.** Dual-axis heights cannot be compared as equal counts, and correlation is descriptive rather than inferential.

### Population-normalized map

![Cases per 100,000 with a zero-based integer legend](screenshots/rates.png)

**What it shows:** The full-range per-100k map with a linear zero-based legend at 0, 10,000, 20,000, 30,000, and ≥40,000.

**Why it matters:** It shows the population-normalized extension and how readable integer ticks expose county-rate differences.

**Result.** The rate map uses a linear scale beginning at zero; values above the upper limit share the highest color while actual values remain available on hover.

**Evidence.** The full-range rate legend uses the ticks above, and the main county-rate distribution is more distinguishable than under the earlier logarithmic rate scale.

**Explanation.** A zero-based linear rate scale makes the units explicit without changing the underlying API values.

**Limitations.** Color limits adapt to the selected metric and date range, so colors across selections do not imply the same numeric rate.

## Code evolution and design choices

I kept the required county map and county/state comparison, then added geographic naming, population/date controls, and trajectory similarity. Caching and indexed SQLite queries support repeated exploration, while unmapped records—including NYC's combined jurisdiction—remain in state totals rather than receiving fabricated county assignments. I retained the log count scale, zero-based integer rate legend, visible state borders, dual-axis labels, and asynchronous request safeguards after checking the dashboard's display trade-offs.

## AI assistance

OpenAI Codex assisted with the Flask backend, frontend, tests, README editing, scale design, state borders, correlation explanation, and browser validation. I supplied the architecture and extensions, reviewed the rendered dashboard and saved results, selected the interpretations, and remain responsible for the implementation and limitations. The validation reported above was run by Codex rather than presented as an independent manual check.
