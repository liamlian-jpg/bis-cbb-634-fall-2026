# BIS/CBB 634 — Fall 2026 Portfolio

**Name:** Liam Lian  
**NetID:** xl758  
**Course:** Computational Methods for Informatics

## What have been Improved since Milestone II

- Studio 4 now explains the practical informatics value of the PubMed pipeline and records the GitHub API request date so repository counts and star totals are clearly identified as time-specific results.
- Studio 5 now interprets the PCA plots more precisely by identifying PC0 as the clearest separation direction and distinguishing visual overlap from biological conclusions.
- Studio 6 now checks population conservation across the SIR reference run, step-size curves, and sensitivity grid, and clarifies threshold behavior, operational peak interpretation, RESTful API design, 3Rs, and the finite-difference step choice.
- Across the affected READMEs, results are presented more directly with supporting evidence and explicit limitations.

## Exercises

- [Studio 1 — Standards exercises](standard-exercises/README.md)
- [Studio 2 — Data structures and analysis of algorithms](dsaa-exercises/README.md)
- [Studio 3 — Big Data](big-data-exercises/README.md)
- [Studio 4 — Internet and APIs](Internet-APIs-exercises/README.md)
- [Studio 5 — Data Exploration 2: PubMed Pipeline, Embeddings, and PCA](data-exploration-exercises/README.md)
- [Studio 6 — Calculus and iterative algorithms](calculus-iterative-exercises/README.md)
- [Studio 7 — Dynamic Programming](dynamic-programming/README.md)
- [Studio 8 — Parallel Programming: Merge Sort](parallel-programming/README.md)
- [Studio 9 — Flask and Plotly: COVID Atlas](covid-dashboard/README.md)

## Organization

Studio 1 exercises share the `standard-exercises/` folder. Their notebooks, README, figures, helper scripts, and required local data live directly in that folder, without additional subfolders. The COVID analysis includes annotated peak-date plots, an independent check against cumulative totals, and synthetic edge-case assertions.

Studio 2 exercises share the `dsaa-exercises/` folder and one README. Exercise 1 (1a–1h) covers XML patient data, binary search, and age/gender range queries. Exercise 2 (2a–2c) covers sorting algorithms, runtime benchmarks, log-log analysis, and algorithm selection. Both exercises are complete and documented with notebooks, outputs, and design explanations. The folder also contains figures, saved benchmark results, and a standalone validation script with synthetic test inputs. The sorting benchmark spans n=10–10,000, saves all repeated timings, and compares full-range with large-n slopes. The course XML input remains local.

Studio 3 covers Bloom filter spelling suggestions, a resumable parallel evaluation of 69 configurations, and a combined performance graph. Its README documents reconstruction leakage, metric definitions, capacity thresholds, expanded edit spaces, and cryptographic versus non-cryptographic hashing. The folder includes the notebook, worker module, final CSV, checkpoint, and figure.

Studio 4 uses the `Internet-APIs-exercises/` folder for PubMed XML retrieval and abstract processing, plus GitHub REST API queries for user metadata and repository star totals. It includes Python scripts, validation code, saved XML/text/CSV/JSON results, and a README describing the API workflow and findings.

Studio 5 uses the `data-exploration-exercises/` folder for exploring the supplied 2023 PubMed embeddings and building a configurable 2025 literature-retrieval, SPECTER embedding, and PCA pipeline. It includes the working notebook, six component-pair plots, an interactive 3D plot, the saved search record, and a README with results, discussion, design choices, and AI assistance. Course input data and generated embedding databases remain local.

Studio 6 uses the `calculus-iterative-exercises/` folder for a custom Explicit Euler SIR simulation and bounded gradient descent against the course simulation API. It includes Python scripts, step-size validation, parameter-sensitivity plots, a cached request ledger, multi-start optimization results, and a README with findings, design choices, and AI assistance.

Studio 7 uses the `dynamic-programming/` folder for forward and reverse DAG sweeps, co-optimal pathway counts, and bottleneck identification in the synthetic EGFR-to-MYC network. It includes the executed notebook, Python scripts, network figures, saved results, validation tests, and a README with analytical answers, design choices, and AI assistance. The original Canvas PDF and input CSV remain local.

Studio 8 uses the `parallel-programming/` folder for fixed-pool Merge Sort, correctness tests, and the 2/4/6/8-worker benchmark through ten million elements. It includes raw timings, summary statistics, a log-log scaling chart, and README analyses of crossover sizes, Amdahl's Law, and distributed-memory trade-offs. Supplementary phase profiling includes instrumented timings, transfer controls, and a separate report. The original assignment remains local; the main benchmark analysis uses the expanded experiment, with the earlier published run retained separately.

Studio 9 uses the `covid-dashboard/` folder for an interactive Flask/Plotly COVID-19 archive explorer. It includes county maps, county-versus-state time series, geographic naming, population/date controls, Pearson trajectory similarity, regression tests, and running-app screenshots. Source downloads, SQLite/cache files, the virtual environment, and course PDFs remain local.
