# Studio 6 — Calculus and iterative algorithms

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026
**Author:** Liam Lian (xl758)

This folder contains a population-level SIR simulation and a two-dose optimization experiment using the course simulation API. The maintained scripts and saved CSV/JSON outputs provide the computational evidence; the figures below summarize the main results.

## Exercise 1 — SIR models

### 1. Baseline simulation

**Result.** The baseline reached **47,780.91 concurrently infectious people on day 51.41**. Infection first fell below one person on day **181.25**.

![Baseline infectious population from introduction through clearance](baseline.png)

**What it shows:** The full infectious-population trajectory from introduction through clearance.
**Why it matters:** It places the reported peak and clearance time on the same simulation path.

**Evidence.** The scenario uses the 2020 New Haven city census count **N = 134,023**, with initial counts `S=134,022`, `I=1`, and `R=0`; β = **0.35/day** and γ = **0.10/day**. The [solver](sir.py) returns the full time series, and [sir_analysis.py](sir_analysis.py) checks `S + I + R = N` for the reference run, step-size curves, and sensitivity grid. The latest local run's maximum conservation error was **2.39 × 10⁻⁹ people**. The integer-day summary is saved in [baseline.csv](baseline.csv).

**Explanation.** The index case is counted inside the fixed population, and zero removed people represents the stated novel-pathogen scenario. The reported peak is a concurrent infectious count, not cumulative infections.

**Limitations.** These are scenario inputs, not estimates of a specific pathogen or clinical workload. Hospital demand would also require admission risk, timing, and length of stay. [U.S. Census Bureau, 2020 Census Table P1](https://data.census.gov/table/DECENNIALPL2020.P1?g=160XX00US0952000)

### 2. Step-size validation and peak extraction

**Result.** The finer comparison run (`dt = 0.005` days) peaked on day **51.39** at **47,770.37** people. The largest candidate satisfying the timing, peak-magnitude, and full-curve criteria was **`dt = 0.01` days**.

| Step (days) | Peak day | Peak infectious | Clearance day | Maximum curve error |
| ---: | ---: | ---: | ---: | ---: |
| 2.00 | 62.00 | 51,951.73 | 176.00 | 62.08% |
| 0.50 | 54.00 | 48,826.90 | 180.00 | 18.81% |
| 0.10 | 51.90 | 47,970.92 | 181.00 | 3.70% |
| 0.05 | 51.60 | 47,865.30 | 181.15 | 1.76% |
| 0.01 | 51.41 | 47,780.91 | 181.25 | 0.20% |

![Infectious population curves at five time steps](step-comparison.png)

**What it shows:** The five infectious-population curves produced by the candidate Euler step sizes.
**Why it matters:** It makes the timing and curve-shape errors from larger steps visible rather than reporting only a peak value.

**Evidence.** Candidates were compared with the `dt = 0.005` run over the shared observation period. The selection limits were 0.25 days for peak timing, 0.5% for peak magnitude, and 1% for maximum curve error; the full metrics are in [step-validation.csv](step-validation.csv). A separate 20-day stress run produced a negative compartment at day 140 and was rejected. The baseline reproduction number is β/γ = **3.5**.

**Explanation.** `dt = 0.05` passes the two peak checks but fails the full-curve limit at 1.76%, so the curve criterion determines the selected step.

**Limitations.** The validation concerns this SIR scenario and these candidate steps; it does not establish a universal step size for other parameter settings.

### 3. Parameter uncertainty and sensitivity

**Result.** The sensitivity grid varies β from **0.20 to 0.50/day** in increments of 0.025 and γ from **0.06 to 0.14/day** in increments of 0.01. Across **117 runs**, peak times range from **31.85 to 172.97 days** and peak counts from **6,746.89 to 83,879.70**.

![Peak day by transmission and removal rate](peak-day.png)

**What it shows:** Peak day across the β–γ grid.
**Why it matters:** It shows how transmission and removal rates shift the timing of the infectious peak.

![Peak infectious count by transmission and removal rate](peak-size.png)

**What it shows:** Peak infectious count across the same β–γ grid.
**Why it matters:** It shows the range of concurrent infectious burden associated with the parameter choices.

**Evidence.** Initial counts and `dt = 0.01` remain fixed; the full grid is in [sensitivity.csv](sensitivity.csv). Halving the step at all four grid corners changed peak timing by at most **0.03 days** and peak magnitude by less than **0.032%**.

At γ = 0.10/day:

| β (per day) | Peak day | Peak infectious (people) |
| ---: | ---: | ---: |
| 0.200 | 116.74 | 20,568 |
| 0.225 | 95.85 | 26,161 |
| 0.325 | 56.57 | 44,199 |
| 0.350 | 51.41 | 47,781 |
| 0.475 | 35.51 | 61,879 |
| 0.500 | 33.46 | 64,115 |

**Explanation.** At the baseline γ, increasing β by the same 0.025/day changes the peak by about **5,593 people** between β = 0.200 and 0.225, versus **2,237** between β = 0.475 and 0.500. Lowering β from 0.35 to 0.325 delays the peak by 5.16 days; lowering it to 0.30 delays it by 11.52 days on the sampled grid. The latter is a 14.3% reduction in β.

The time to peak is especially sensitive near the threshold `R₀ = β/γ = 1`; the present grid has `R₀` from about 1.43 to 8.33 and does not densely sample that threshold. Peak infectious count describes simultaneous demand for isolation, staffing, and hospital capacity; it is not cumulative infection. In this scenario, fewer infectious contacts act through β, while changing γ represents faster removal or recovery.

**Limitations.** The β–γ ranges are illustrative and do not by themselves establish hospital overload, an intervention effect outside the model, or a causal biological mechanism.

### Exercise 1 — Code evolution and design choices

I used a fixed New Haven population, a shared-state Euler update, one reference run, candidate-step validation, and a 13 × 9 sensitivity grid. The final design keeps the raw curves, conservation checks, and full-curve error because peak values alone can hide timing or shape errors.

### Exercise 1 — AI assistance

OpenAI Codex assisted with the scenario, tolerances, grid, figures, conservation checks, and README editing. I selected the final settings and interpretations and remain responsible for the results; the checks were automated rather than an independent manual rerun by me.

## Exercise 2 — In silico synergy optimization

### 1. API architecture and request handling

**Result.** The course endpoint returns one numerical disease-burden score for two dose coordinates, but its interface is **not RESTful**: it exposes a CGI script and implementation language, uses a function-like URL, and returns a bare number rather than a named resource representation.

**Evidence.** [optimize.py](optimize.py) sends a GET request to `/cgi-bin/error_function.py` with coordinates `a` and `b`, uses a course-specific `User-Agent`, spaces live requests at least one second apart within a run, checks HTTP responses, and keeps a persistent cache. Failed empty scores are recorded in [api_scores.csv](api_scores.csv) and count toward the budget.

**Explanation.** A resource-oriented design could use `/assays/{id}/response` and structured JSON, with consistent resource names, dose units, score definitions, and error responses. The 3Rs map to this in-silico workflow as **Reduction** through cache and ledger reuse, **Refinement** through bounded stopping gradient descent, and **Replacement** outside the exercise because no new animal experiment is performed.

**Limitations.** The service is a simulated course API, not evidence of safety or efficacy in an animal or clinical system. The default replay makes zero new API requests; `--live` is the explicit live option.

### 2. Bounded gradient descent

**Result.** The solver uses a finite-difference increment of **0.00001**, an initial learning rate of **0.15**, projected doses in `[0, 1]`, a projected-gradient tolerance of **0.0001**, a maximum of **40 iterations per start**, and a shared **150-request** ceiling. All four starts reached the gradient criterion after two accepted steps.

**Evidence.** At `(0.40, 0.20)`, the recorded scores change from `1.294915` to `1.294896` and `1.294917` at the finite-difference probes; the two accepted updates give `1.294915 → 1.002950 → 1.000000`. That run used 9 distinct doses and had a final projected gradient norm of 0.000000 at the recorded precision.

**Explanation.** The increment is `10^-5` of the unit dose range: small enough for a local slope and distinguishable in the saved decimal-valued responses. The solver reuses the current score, uses a backward difference near the upper bound, adapts the learning rate from the displacement and gradient change, halves a trial step when sufficient decrease fails, and projects each trial dose back into `[0, 1]`.

**Limitations.** The ledger does not contain a full multi-`h` sensitivity sweep, so 0.00001 is a numerical-resolution choice rather than a universally optimal value. The finite-difference search describes the simulated surface at the evaluated points.

### 3. Multi-start search and optima

**Result.** Under the course specification of one global and one suboptimal local minimum, the basin near **(0.712, 0.169)** is the global minimum and the basin near **(0.216, 0.689)** is the higher local minimum.

| Initial (a, b) | Final (a, b), rounded | Disease burden | Additional distinct doses |
| --- | --- | ---: | ---: |
| (0.40, 0.20) | (0.7120, 0.1690) | 1.00000000015 | 9 |
| (0.80, 0.80) | (0.2160, 0.6890) | 1.10000000005 | 9 |
| (0.15, 0.85) | (0.2160, 0.6890) | 1.10000000005 | 6 |
| (0.85, 0.15) | (0.7120, 0.1690) | 1.00000000015 | 6 |

**Evidence.** The four trajectories and stopping diagnostics are saved in [optimization.json](optimization.json). Both minima were reached twice. The ledger records **30 distinct evaluated doses in 31 request attempts**, including the interrupted third run.

**Explanation.** Agreement across starts identifies two observed basins on this deterministic simulated surface; the lower recorded burden is the better of the two specified minima.

**Limitations.** The two simulated burden scores establish neither safety nor readiness for a clinical trial. An unknown experimental surface would require prespecified improvement, reproducibility, safety evidence, and confirmation near the proposed dose pair.

### Exercise 2 — Code evolution and design choices

I kept four separated starts, a shared request ledger, projected bounds, and one row per start so the two basins and query accounting remain visible. The scripts contain the request, cache, and stopping mechanics.

### Exercise 2 — AI assistance

OpenAI Codex assisted with the optimizer, starting points, numerical settings, live execution, offline replay, and README editing. I reviewed the trajectories and selected the final interpretations and limitations.
