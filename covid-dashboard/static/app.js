/* All charts consume the Flask JSON API. No raw CSV data enters the browser. */
"use strict";
const $ = (id) => document.getElementById(id);
const number = new Intl.NumberFormat("en-US", {maximumFractionDigits: 0});
const config = {responsive: true, displaylogo: false, modeBarButtonsToRemove: ["lasso2d", "select2d"], toImageButtonOptions: {format: "png", scale: 2}};
const chartFont = {family: "Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", color: "#68707d", size: 11};
// Explicit Plasma stops: not every Plotly.js bundle recognizes the Python scale name.
const plasma = [[0, "#0d0887"], [1/9, "#46039f"], [2/9, "#7201a8"], [3/9, "#9c179e"],
  [4/9, "#bd3786"], [5/9, "#d8576b"], [6/9, "#ed7953"], [7/9, "#fb9f3a"], [8/9, "#fdca26"], [1, "#f0f921"]];
const stateCodes = "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split(" ");
let meta, geojson, selected = "09009", epoch = 0, controller;
let renderQueue = Promise.resolve();
let active = {metric: "cases", scale: "count", mode: "daily", start: "", end: ""};
const countyNames = new Map();

async function getJSON(url, signal) {
  const response = await fetch(url, {signal});
  if (!response.ok) {
    let message = `Request failed (${response.status}).`;
    try { message = (await response.json()).error || message; } catch (_) { /* keep HTTP message */ }
    throw new Error(message);
  }
  return response.json();
}
function status(id, message = "", error = false) {
  const element = $(id);
  element.textContent = message;
  element.classList.toggle("d-none", !message);
  element.classList.toggle("error", error);
}
function globalError(message = "") {
  $("global-error").textContent = message;
  $("global-error").classList.toggle("d-none", !message);
}
function units(data) { return data.scale === "per100k" ? "per 100,000" : "count"; }
function titleCase(word) { return word.charAt(0).toUpperCase() + word.slice(1); }

// log1p includes zero; the signed extension preserves negative reporting corrections.
function logColor(value, softening = 1) { return Math.sign(value) * Math.log10(1 + Math.abs(value) / softening); }
function logarithmicColors(values, softening = 1) {
  const transform = (value) => logColor(value, softening);
  const finite = values.filter((value) => value !== null && Number.isFinite(value));
  const min = Math.min(0, ...finite);
  const max = Math.max(0, ...finite) || (min === 0 ? 1 : 0);
  const lower = transform(min), upper = transform(max);
  const candidates = new Set([min, 0, max]);
  for (let power = 0; power <= Math.ceil(Math.log10(Math.max(1, -min, max))); power++) {
    for (const value of [-(10 ** power), 10 ** power]) {
      if (value > min && value < max) candidates.add(value);
    }
  }
  // Keep the requested 1M reference visible when it falls inside the range.
  if (max > 1000000) candidates.add(1000000);
  const priority = [min, max, 0, ...(max > 1000000 ? [1000000] : [])];
  const ticks = [...new Set(priority)];
  for (const value of [...candidates].sort((a, b) => a - b)) {
    if (ticks.every((tick) => Math.abs(transform(value) - transform(tick)) > (upper - lower) * 0.075)) ticks.push(value);
  }
  ticks.sort((a, b) => a - b);
  const labels = new Intl.NumberFormat("en-US", {notation: "compact", maximumFractionDigits: 1});
  return {
    z: values.map((value) => value !== null && Number.isFinite(value) ? transform(value) : null),
    min: lower, max: upper, ticks: ticks.map(transform), labels: ticks.map((value) => labels.format(value)),
    signed: min < 0, title: min < 0 ? "Signed log" : "Log scale",
    description: min < 0 ? "signed logarithmic colors" : "logarithmic colors",
    note: "",
  };
}

function rateColors(values) {
  const finite = values.filter((value) => value !== null && Number.isFinite(value)).sort((a, b) => a - b);
  const quantile = (p) => {
    const position = (finite.length - 1) * p, left = Math.floor(position), fraction = position - left;
    return finite[left] + (finite[Math.min(left + 1, finite.length - 1)] - finite[left]) * fraction;
  };
  const min = 0;
  const percentile = finite.length ? quantile(0.98) : 0;
  const target = percentile > 0 ? percentile : Math.max(1, finite.at(-1) ?? 0);
  // Round upward to a readable integer step (1, 2, 5 × a power of ten).
  const roughStep = target / 4;
  const magnitude = 10 ** Math.floor(Math.log10(roughStep));
  const multiplier = [1, 2, 5, 10].find((value) => value * magnitude >= roughStep);
  const step = Math.max(1, multiplier * magnitude);
  const intervals = Math.ceil(target / step);
  const max = intervals * step;
  const ticks = Array.from({length: intervals + 1}, (_, index) => index * step);
  const format = new Intl.NumberFormat("en-US", {maximumFractionDigits: 0});
  const labels = ticks.map((value) => format.format(value));
  if (finite.at(-1) > max) labels[labels.length - 1] = "≥ " + labels.at(-1);
  return {
    // Keep original rates; Plotly saturates colors outside zmin/zmax only.
    z: values.map((value) => value !== null && Number.isFinite(value) ? value : null),
    min, max, ticks, labels, title: "Linear scale", description: "linear colors · starts at zero",
    note: "Color scale starts at zero; the upper limit rounds the 98th percentile up to a readable integer step. Values above the limit share the top color; hover shows exact rates. Limits adapt when filters change." +
      (finite[0] < 0 ? " Negative reporting revisions use the zero color; hover retains their signed values." : ""),
  };
}

async function drawMap(data) {
  const finite = data.z.filter((v) => v !== null && Number.isFinite(v));
  // Count colors use a 1,000-report softening constant: about 87% below 1M
  // at the full-history maximum. Rates use robust linear limits for contrast.
  const colors = data.scale === "count" ? logarithmicColors(data.z, 1000) : rateColors(data.z);
  await Plotly.react("map", [{
    type: "choropleth", geojson, featureidkey: "id", locationmode: "geojson-id",
    locations: data.locations, z: colors.z, text: data.text,
    colorscale: plasma, zmin: colors.min, zmax: colors.max, hovertemplate: "%{text}<extra></extra>",
    marker: {line: {color: data.locations.map((fips) => fips === selected ? "#00c6b4" : "#ffffff"), width: data.locations.map((fips) => fips === selected ? 2 : 0.15)}},
    colorbar: {title: {text: `${titleCase(data.metric)}<br>${units(data)}<br>${colors.title}`, font: {size: 11}}, thickness: 12, len: 0.7, outlinewidth: 0, tickmode: "array", tickvals: colors.ticks, ticktext: colors.labels, x: 0.98},
  }, {
    // Layout subunit lines sit beneath county fills; a transparent trace puts
    // state outlines above them. Skip hover so county tooltips/clicks still work.
    type: "choropleth", locationmode: "USA-states", locations: stateCodes,
    z: stateCodes.map(() => 0), zmin: 0, zmax: 1,
    colorscale: [[0, "rgba(0,0,0,0)"], [1, "rgba(0,0,0,0)"]],
    marker: {line: {color: "#ffffff", width: 1.3}},
    showscale: false, showlegend: false, hoverinfo: "skip",
  }], {
    margin: {l: 5, r: 65, t: 5, b: 5}, paper_bgcolor: "#ffffff", font: chartFont,
    geo: {scope: "usa", projection: {type: "albers usa"}, showland: true, landcolor: "#e4e7eb", bgcolor: "#ffffff", showlakes: false, showsubunits: true, subunitcolor: "#ffffff", subunitwidth: 1.5},
    uirevision: "county-map",
  }, config);
  $("map-subtitle").textContent = `${titleCase(data.metric)} · ${units(data)} · ${colors.description} · ${data.start} to ${data.end}`;
  let scaleNote = $("map-scale-note");
  if (!scaleNote) {
    scaleNote = document.createElement("p"); scaleNote.id = "map-scale-note";
    scaleNote.className = "panel-subtitle";
    $("map-subtitle").after(scaleNote);
  }
  scaleNote.textContent = colors.note;
  scaleNote.classList.toggle("d-none", !colors.note);
  $("total-label").textContent = `MAPPED ${data.metric.toUpperCase()} IN RANGE`;
  $("total-count").textContent = number.format(data.counties.reduce((sum, row) => sum + (row.count ?? 0), 0));
  $("mapped-count").textContent = number.format(finite.length);
  // Plotly's event emitter survives react; replace the listener rather than accumulating it.
  $("map").removeAllListeners("plotly_click");
  $("map").on("plotly_click", (event) => {
    const fips = event.points?.[0]?.location;
    if (fips) selectCounty(fips);
  });
}

async function drawTrend(data) {
  const unit = units(data), measure = titleCase(data.metric);
  const mode = data.mode === "daily" ? "Daily new · 7-day average" : "Cumulative totals";
  const valueFormat = data.mode === "daily" || data.scale === "per100k" ? ",.2f" : ",.0f";
  const traces = [
    {x: data.dates, y: data.county_values, name: "County · left axis", type: "scatter", mode: "lines", line: {color: "#6341b9", width: 2.4}, connectgaps: false,
      hovertemplate: `%{x}<br>${data.county.name}: %{y:${valueFormat}}<extra>County</extra>`},
    {x: data.dates, y: data.state_values, name: "State · right axis", yaxis: "y2", type: "scatter", mode: "lines", line: {color: "#bf6a22", width: 1.9, dash: "dot"}, connectgaps: false,
      hovertemplate: `%{x}<br>${data.state.name}: %{y:${valueFormat}}<extra>State</extra>`},
  ];
  const narrow = window.innerWidth < 768;
  await Plotly.react("timeseries", traces, {
    margin: {l: narrow ? 63 : 78, r: narrow ? 63 : 78, t: 45, b: 48}, paper_bgcolor: "#ffffff", plot_bgcolor: "#ffffff", font: chartFont,
    hovermode: "x unified", legend: {orientation: "h", y: 1.15, x: 0, font: {size: 10}},
    xaxis: {title: {text: "Report date", standoff: 8}, showgrid: false, nticks: narrow ? 4 : 7},
    yaxis: {title: {text: `County ${data.metric} (${unit})`, font: {color: "#6341b9", size: 10}}, tickfont: {color: "#6341b9"}, gridcolor: "#edf0f3", zerolinecolor: "#d4d8e0", rangemode: "tozero", tickformat: "~s"},
    yaxis2: {title: {text: `State ${data.metric} (${unit})`, font: {color: "#a65c1d", size: 10}}, overlaying: "y", side: "right", tickfont: {color: "#a65c1d"}, showgrid: false, zeroline: false, rangemode: "tozero", tickformat: "~s"},
    uirevision: `${selected}-${data.metric}-${data.scale}-${data.mode}-${data.dates[0]}-${data.dates.at(-1)}`,
  }, config);
  $("selected-title").textContent = `${data.county.name}, ${data.county.state}`;
  $("trend-subtitle").textContent = `${measure} · ${mode} · ${data.county.state} comparison`;
  $("population-count").textContent = data.county.population ? number.format(data.county.population) : "Unavailable";
  $("selected-fips").textContent = data.county.fips;
  if (data.county_values.every((value) => value === null)) {
    status("trend-status", "County values are unavailable for this measure, population, or date range. The state series may still be available.", true);
  }
}

function drawSimilar(data) {
  $("similar-list").replaceChildren();
  status("similar-status", data.message);
  data.matches.forEach((county, index) => {
    const li = document.createElement("li");
    const button = document.createElement("button");
    button.type = "button"; button.className = "similar-button";
    button.setAttribute("aria-label", `Explore ${county.name}, ${county.state}, correlation ${county.correlation.toFixed(3)}`);
    const rank = document.createElement("span"); rank.className = "rank"; rank.textContent = String(index + 1).padStart(2, "0");
    const detail = document.createElement("span"); detail.className = "match-detail";
    const name = document.createElement("span"); name.className = "match-name"; name.textContent = county.name;
    const state = document.createElement("span"); state.className = "match-state"; state.textContent = `${county.state} · ${county.overlap_days} days`;
    const score = document.createElement("span"); score.className = "match-score"; score.textContent = county.correlation.toFixed(3); score.title = "Pearson correlation";
    detail.append(name, state); button.append(rank, detail, score); li.append(button); $("similar-list").append(li);
    button.addEventListener("click", () => selectCounty(county.fips));
  });
}

async function refresh() {
  const version = ++epoch;
  controller?.abort(); controller = new AbortController();
  globalError();
  status("map-status", "Updating map…"); status("trend-status", "Loading county & state…"); status("similar-status", "Comparing trajectories…");
  $("similar-list").replaceChildren();
  const parameters = new URLSearchParams(active);
  const tasks = [
    {url: `/api/map?${parameters}`, id: "map-status", draw: drawMap},
    {url: `/api/timeseries/${selected}?${parameters}`, id: "trend-status", draw: drawTrend},
    {url: `/api/similar/${selected}?${parameters}`, id: "similar-status", draw: drawSimilar},
  ];
  await Promise.all(tasks.map(async (task) => {
    try {
      const data = await getJSON(task.url, controller.signal);
      if (version !== epoch) return;
      // Serialize Plotly renders too: a slow old render cannot overwrite a newer selection.
      renderQueue = renderQueue.catch(() => {}).then(async () => {
        if (version !== epoch) return;
        status(task.id);
        await task.draw(data);
      });
      await renderQueue;
    } catch (error) {
      if (error.name !== "AbortError" && version === epoch) status(task.id, `${error.message} Try applying the filters again.`, true);
    }
  }));
}

function selectCounty(fips) {
  if (!meta?.counties.some((county) => county.fips === fips)) return;
  selected = fips;
  $("county-search").value = "";
  refresh();
}
function readFilters() {
  const start = $("start").value, end = $("end").value;
  if (!start || !end || start > end || start < meta.start_date || end > meta.end_date) {
    globalError(`Choose a start date on or before the end date, within ${meta.start_date}–${meta.end_date}.`); return false;
  }
  active = {metric: $("metric").value, scale: $("scale").value, mode: $("mode").value, start, end};
  return true;
}

async function init() {
  try {
    if (!window.Plotly) throw new Error("Plotly could not load. Check your internet connection or CDN access, then reload.");
    [meta, geojson] = await Promise.all([getJSON("/api/meta"), getJSON("/api/geojson")]);
    const fragment = document.createDocumentFragment();
    meta.counties.forEach((county) => {
      const label = `${county.name}, ${county.state} (${county.fips})`;
      countyNames.set(label, county.fips);
      const option = document.createElement("option"); option.value = label; fragment.append(option);
    });
    $("county-options").append(fragment);
    selected = meta.default_fips;
    $("filters").addEventListener("submit", (event) => { event.preventDefault(); if (readFilters()) refresh(); });
    ["metric", "scale"].forEach((id) => $(id).addEventListener("change", () => { if (readFilters()) refresh(); }));
    $("mode").addEventListener("change", () => { active.mode = $("mode").value; refresh(); });
    $("reset-filters").addEventListener("click", () => {
      $("filters").reset(); $("mode").value = "daily"; if (readFilters()) refresh();
    });
    $("county-form").addEventListener("submit", (event) => {
      event.preventDefault(); const value = $("county-search").value.trim();
      const fips = countyNames.get(value) || value;
      if (meta.counties.some((county) => county.fips === fips)) selectCounty(fips);
      else globalError("Choose a county from the suggestions or enter a valid five-digit FIPS code.");
    });
    if (readFilters()) await refresh();
  } catch (error) {
    globalError(error.message);
    ["map-status", "trend-status", "similar-status"].forEach((id) => status(id, "Unable to initialize the dashboard. Reload to retry.", true));
  }
}
init();
