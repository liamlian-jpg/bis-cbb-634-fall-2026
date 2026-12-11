# Studio 8 — Parallel Programming: Merge Sort

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026
**Author:** Liam Lian (xl758)

This exercise parallelizes the previous studio's Merge Sort (`alg2`) with Python's `multiprocessing` module. A fixed worker pool sorts independent blocks while the supplied serial baseline remains unchanged; the saved benchmarks measure wall-clock effects rather than changing the total asymptotic sorting work.

## Code and outputs

The maintained implementation, tests, benchmark scripts, saved summaries, raw timings, scaling/speedup figures, and supplementary phase profile are in this folder. The current comparison uses [benchmark-large-2468-summary.csv](benchmark-large-2468-summary.csv), [benchmark-large-2468-runs.csv](benchmark-large-2468-runs.csv), and [benchmark-large-2468-environment.json](benchmark-large-2468-environment.json); earlier one-million-element records remain separate.

The benchmark generates its own inputs and uses the Python standard library; plotting uses Matplotlib from [requirements.txt](requirements.txt). The key reproduction entry points are [parallel_sort.py](parallel_sort.py), [test_parallel_sort.py](test_parallel_sort.py), [benchmark.py](benchmark.py), [plot_speedup_extension.py](plot_speedup_extension.py), and [phase-profiling.md](phase-profiling.md).

## 1a — Parallel architecture and granularity

**Result.** `parallel_alg2` partitions an input into `min(p, n)` contiguous nonempty blocks, sorts one block per fixed-pool worker with the unchanged serial `alg2`, and merges returned blocks in coordinator-side pairwise rounds.

**Evidence.** Balanced blocks differ in size by at most one. An unmatched run carries forward in an odd-sized merge round. Empty/singleton inputs, one-worker requests, and inputs below the default `min_parallel_size=2` use the serial fallback.

**Explanation.** Independent block sorts can overlap, but total work remains `O(n log n)`: block sorting contributes `O(n log(n/p))` total work and pairwise merging contributes `O(n log p)`. A fixed pool avoids the `2n - 2` child-process creations that recursive process spawning would require for a Merge Sort recursion tree with `n` leaves.

**Limitations.** This is a single-machine, in-memory design. Process startup, serialization/transfer, pool cleanup, chunk memory, and serial coordinator merging add overhead; more workers therefore do not guarantee proportional speedup. The cutoff of 2 is a demonstration setting, not a measured crossover.

## 1b — Implementation and correctness verification

**Result.** The parallel implementation preserves the serial result and input list across the tested edge cases.

**Evidence.** The test suite covers empty and singleton inputs, duplicates and all-equal lists, odd lengths and uneven blocks, odd merge-run counts, sorted and reverse-sorted inputs, more workers than elements, seeded random inputs of **100,001 integers** and **10,001 finite floats** using seed 634, one-worker and cutoff fallbacks, input preservation, merge exhaustion, and invalid worker/cutoff settings. Every end-to-end case matches both the unchanged `alg2` and Python's `sorted()`.

Validation on **November 19, 2026** passed all **9 test methods** on macOS with Python 3.12.6 using real spawned processes. A separate AST comparison confirmed that the serial `alg2` matches the previous studio notebook.

**Explanation.** The worker function is module-level, execution is guarded, and the explicit `spawn` context makes the pool safe for the tested script execution. Correctness is evaluated separately from performance.

**Limitations.** The input contract is a Python list of mutually comparable, picklable values. NaN ordering and stable ordering of distinct objects with equal keys are outside these tests; the supplied baseline selects from the right on ties and is not a stable-sort reference.

## 1c — Benchmarking and scaling

**Result.** The current comparison measures **2, 4, 6, and 8 workers** across eleven sizes from **100 through 10,000,000 elements**. Each size/configuration has five repetitions, for **275 timed sorts**; every output matches `sorted()` and every input remains unchanged.

**Evidence.** The run was recorded on **November 19, 2026** on an Apple M3 with 8 physical/logical CPU cores and 16 GiB RAM, macOS 14.6, and Python 3.12.6 (arm64). The timer includes the complete sorting call—pool startup, partitioning, transfer, worker sorting, cleanup, and coordinator merging—but excludes data generation, correctness checks, and output writing. The primary statistic is the median of five times; error bars use inclusive Q1–Q3.

![Log-log runtimes and speedup through ten million elements](benchmark-large-2468-scaling.png)

**What it shows:** Log-log runtime curves and median speedup for serial, 2-, 4-, 6-, and 8-worker runs across the measured input sizes.

**Why it matters:** It shows both the small-input overhead and the larger-input region where parallel sorting becomes faster.

| Input size n | Serial (s) | 2 workers (s) | 4 workers (s) | 6 workers (s) | 8 workers (s) |
|---:|---:|---:|---:|---:|---:|
| 100 | 0.000111 | 0.100022 | 0.075231 | 0.084234 | 0.147124 |
| 316 | 0.000525 | 0.080294 | 0.087279 | 0.092584 | 0.109359 |
| 1,000 | 0.001877 | 0.066415 | 0.069541 | 0.096393 | 0.108899 |
| 3,162 | 0.006341 | 0.077875 | 0.080676 | 0.086614 | 0.098716 |
| 10,000 | 0.018389 | 0.078231 | 0.109882 | 0.098230 | 0.096328 |
| 31,623 | 0.048380 | 0.090629 | 0.085217 | 0.115388 | 0.114742 |
| 100,000 | 0.155532 | 0.150262 | 0.120002 | 0.129213 | 0.138265 |
| 316,228 | 0.536009 | 0.350074 | 0.247767 | 0.230462 | 0.271352 |
| 1,000,000 | 1.900762 | 1.196257 | 0.875283 | 1.089339 | 0.771125 |
| 3,162,278 | 6.409549 | 3.586064 | 2.646144 | 2.402718 | 2.164977 |
| 10,000,000 | 24.633972 | 12.425578 | 9.121487 | 8.209129 | 8.215352 |

At **n = 10,000,000**, the serial median is **24.6340 s**:

| Workers | Median (s) | Q1–Q3 (s) | Parallel / serial median | Speedup |
|---:|---:|---:|---:|---:|
| 2 | 12.4256 | 12.3210–12.6877 | 50.44% | 1.9825× |
| 4 | 9.1215 | 8.5573–9.6726 | 37.03% | 2.7007× |
| 6 | 8.2091 | 8.1609–8.4214 | 33.32% | 3.0008× |
| 8 | 8.2154 | 7.9052–8.3079 | 33.35% | 2.9985× |

**Explanation.** All four configurations meet the at-most-70% median-time target at the largest size. Four, six, and eight workers are below 50% and therefore meet the stated extra-credit performance threshold. Six workers have the numerically lowest ten-million-element median, but the difference from eight workers is only **0.00622 s (about 0.076%)**, with substantially overlapping interquartile ranges.

**Limitations.** The measurements cover one Apple M3, one integer input distribution, and the tested range. Worker processes were not pinned to cores, background activity and thermal conditions were not controlled, and five repetitions do not establish a universal performance guarantee. Meeting a measured threshold is not a claim that portfolio credit has been awarded.

## 1d — Speedup, crossover, and systems analysis

### Speedup as input size increases

![Speedup curves and paired-trial variability through ten million elements](benchmark-large-2468-speedup.png)

**What it shows:** Median speedup curves and individual paired-trial speedups on a logarithmic input-size axis.

**Why it matters:** It separates the trend in median speedup from observed run-to-run variability.

**Result.** All four worker configurations first beat the serial median at **n = 100,000** in this experiment. Speedup is not monotonic: six-worker speedup falls from **2.326×** at n = 316,228 to **1.745×** at n = 1,000,000, then rises to **2.668×** and **3.001×** at the two largest sizes. Eight-worker speedup rises from **2.961×** to **2.999×** between n = 3,162,278 and n = 10,000,000.

**Evidence.** The paired-trial scatter preserves the serial and parallel times from the same input/repetition. At n = 100,000, the two-worker reduction is about **3.4%**, so the first crossing is only a sampled observation.

**Explanation.** Larger inputs amortize fixed process startup, while serialization, transfer, and serial merging continue to contribute. The total sorting work remains `O(n log n)`; elapsed-time savings come from overlapping independent block sorts.

**Limitations.** The observed variability was not separately attributed to a specific cause. No CPU-affinity, background-load, or thermal control was used, and the data do not prove a permanent plateau or a measured memory-bandwidth limit.

### Crossover point

**Result.** The measured crossover bracket is **31,623–100,000** for every tested worker count.

| Workers p | Last sampled size slower than serial | First sampled size faster than serial | Observed bracket |
|---:|---:|---:|---|
| 2 | 31,623 | 100,000 | 31,623–100,000 |
| 4 | 31,623 | 100,000 | 31,623–100,000 |
| 6 | 31,623 | 100,000 | 31,623–100,000 |
| 8 | 31,623 | 100,000 | 31,623–100,000 |

**Evidence.** At n = 100,000, serial time is 0.155532 s and two-worker time is 0.150262 s. The current implementation starts a fresh pool, transfers chunks and sorted results, and performs the final merge in the coordinator.

**Explanation.** A useful decomposition is `T_p ≈ setup/communication + worker sorting + coordinator merge`. At n = 100, serial sorting takes about 0.000111 s, so parallel overhead dominates; as n grows, useful block-sort work becomes large enough to offset part of that cost.

**Limitations.** These are brackets on a coarse measured grid, not exact mathematical thresholds or confidence intervals. Individual overhead components were not profiled in this benchmark, so 100,000 is not an optimized cutoff.

### Amdahl's Law and the serial merge bottleneck

**Result.** Using the best ratio of medians at n = 10,000,000 (six workers) gives **S₆ ≈ 3.000802**, an effective parallelizable fraction of **about 80.0%**, and an effective serial fraction of **about 20.0%**.

**Evidence.** The saved unrounded timings are `T₁ = 24.633971750 s` and `T₆ = 8.209128750 s`; the estimate uses `f = (1 - 1/Sₚ) / (1 - 1/p)`. Here `p = 6` refers to configured worker processes, not all eight available cores.

The implementation identifies serial or partly serial stages: chunk construction, `spawn` pool lifecycle, serialization/transfer around `pool.map`, and coordinator-side pairwise merging. With six initial runs, the merge sequence is **6 → 3 → 2 → 1**; the last merge processes all n elements.

**Explanation.** The residual fraction absorbs serial work, process overhead, waiting, memory effects, and scheduling variability. It is not a measured percentage of time spent only in merging or a fraction of source-code lines.

**Limitations.** The fitted fraction is specific to this input size, worker count, machine, and timing method. It is not an invariant of the code or a guaranteed ceiling for other data sizes.

### Why six and eight workers are nearly tied

**Result.** At n = 10,000,000, six workers take **8.209129 s** and eight take **8.215352 s**, with speedups **3.000802×** and **2.998529×**. The observed difference is **0.00622 s (about 0.076%)**, so the runs are practically tied.

**Evidence.** Their interquartile ranges overlap substantially. The supplementary phase profile compared six and eight workers with five paired repetitions of the original function, an instrumented version, and a no-sort transfer control; all **30 calls** passed result and input-preservation checks.

![Supplementary six-versus-eight-worker phase profile](profile-10m-68-phases.png)

**What it shows:** Measured phase timings from the supplementary six-versus-eight-worker follow-up at n = 10,000,000.

**Why it matters:** It separates worker/map time from coordinator merge time when the original aggregate benchmark is nearly tied.

The follow-up did not reproduce the original near-tie: eight workers reduced mean total time by about **8.1%** in both original and instrumented versions. Instrumented map time fell from **3.362 to 2.916 s**, while coordinator merging rose from **0.814 to 0.938 s**. Extra merging offset about **28%** of the map-phase saving. Eight runs require **30,000,000** merge element visits versus **26,666,668** for six runs. The standalone echo map took approximately **0.3 s** and is a communication control, not an additive phase or pure IPC measurement.

**Explanation.** More workers can reduce local sorting time without parallelizing the coordinator's final merge. The phase results support worker sorting as the largest measured component and serial merging as a limit on additional gain.

**Limitations.** The unchanged original function also ran substantially faster overall than in the earlier benchmark, so the follow-up cannot establish the specific cause of the original tie. It remains separate from the original benchmark and the approximately 80% Amdahl estimate; no new serial baseline was measured.

### Python concurrency and distributed trade-offs

**Result.** The local `multiprocessing` pool fits independent in-memory blocks on one machine. For a hypothetical 100-node hospital cluster processing terabytes that do not fit in one machine's RAM, MPI through `mpi4py` is the more appropriate of the two options considered.

**Evidence.** The current function assumes that the coordinator holds the full input, returns every sorted block there, and constructs the complete final list there. A distributed redesign would read partitions near storage, establish global key ranges, retain ordered output partitions, and use external sorting when local RAM is insufficient.

**Explanation.** MPI changes the data flow, not just the import: local sorting, range partitioning, cross-node exchange, distributed merging, and metadata for partition boundaries are required. The performance trade-off shifts toward network traffic, storage bandwidth, synchronization, and workload skew.

**Limitations.** The cluster design is proposed, not implemented or benchmarked. The current local pool does not automatically distribute workers across machines, and a vector of cluster features would not remove the need to distribute storage and merging as well as sorting.

## Code evolution and design choices

I retained the supplied serial `alg2`, selected a fixed pool with balanced blocks and coordinator-side merging, and measured the complete sorting call. The final benchmark uses 2/4/6/8 workers, eleven sizes through 10,000,000 elements, five repetitions, contemporaneous serial baselines, and a separate supplementary phase profile. The cutoff remains 2 so small-input overhead remains observable rather than hidden by a tuned fallback.

## AI assistance

OpenAI Codex assisted with the parallel design, tests, benchmark scripts, Amdahl analysis, phase profiling, README editing, and the local validation runs. I selected the final worker counts and interpretations, reviewed the saved timings and figures, and remain responsible for the submitted results and limitations. The MPI redesign is a proposal, not an implemented benchmark.
