# Dynamic Programming — EGFR-to-MYC Signaling

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026
**Author:** Liam Lian (xl758)

This exercise analyzes a synthetic directed signaling network with forward and reverse dynamic programming (DP). It computes minimum EGFR-to-MYC latency, counts co-optimal pathways, and identifies intermediate nodes shared by every shortest pathway. Edge weights represent post-translational signal-transduction latency in minutes; the results are not evidence about real therapeutic targets.

## Code and outputs

- [Executed notebook](dp.ipynb), [DP implementation](dp_intro.py), [visualization code](visualize_network.py), and [validation code](validate_dp.py)
- [Result summary](results.json), [all-node DP table](node_results.csv), and [four optimal pathways](optimal_paths.csv)
- [Full network input](egfr_myc_large_network.csv) from the assignment's [Canvas file](https://yale.instructure.com/courses/121398/files/13351052/download?download_frd=1)

The input contains **81 nodes** and **141 unique directed edges**. Its SHA-256 is `150ac54b98a7cb04170a4094b66362f97fbce70fb95396d78b94a86dad2a7746`. The notebook, scripts, and validation command reproduce the saved tables, figures, and tests; the original assignment PDF and input CSV remain local.

## Task 1 — Forward DP sweep

**Result.** Forward DP computes `D[v]`, the minimum latency from EGFR to `v`, and `C[v]`, the number of paths attaining that latency. At PIK3CA, routes through GAB1 and SOS1 both arrive at **2.5 minutes**, so `C[PIK3CA] = 2`; the KRAS route takes **5.8 minutes** and is excluded.

**Evidence.** Kahn's topological ordering is used so every incoming dependency is processed before a node. A strictly better candidate replaces both distance and obsolete count; a tied candidate adds its optimal prefixes; a longer candidate changes neither value.

**Explanation.** The source is initialized with `D[EGFR] = 0` and `C[EGFR] = 1`; the source count represents the empty path at EGFR. This preserves path multiplicity through branches and merges.

**Limitations.** `EPSILON = 1e-6` is an absolute floating-point precision guard in minutes, not the biological near-optimal allowance in Question 2. Exact-decimal enumeration confirms the reported ties, but approximate equality is not a globally defined near-optimal budget for arbitrary inputs.

## Task 2 — Reverse DP and bottleneck identification

**Result.** Reverse DP counts tight continuations from each node to MYC. A node is an intermediate bottleneck when `F[v] = C[v] × R[v]` equals the total number of optimal paths, `C[MYC]`; the bottlenecks are **PIK3CA, PDK1, and AKT1**.

**Evidence.** Reverse counts are seeded only at MYC and propagated along edges satisfying the forward-tight condition `D[u] + weight = D[v]` within `EPSILON`. The resulting node table is:

| Node | D (minutes) | C | R | F = C × R | Intermediate bottleneck |
| --- | ---: | ---: | ---: | ---: | --- |
| EGFR | 0.0 | 1 | 4 | 4 | Excluded: source |
| GAB1 | 1.5 | 1 | 2 | 2 | No |
| GRB2 | 1.2 | 1 | 2 | 2 | No |
| SOS1 | 2.0 | 1 | 2 | 2 | No |
| PIK3CA | 2.5 | 2 | 2 | 4 | Yes |
| PDK1 | 4.0 | 2 | 2 | 4 | Yes |
| AKT1 | 5.0 | 2 | 2 | 4 | Yes |
| GSK3B | 6.0 | 2 | 1 | 2 | No |
| MTOR | 6.2 | 2 | 1 | 2 | No |
| MYC | 7.5 | 4 | 1 | 4 | Excluded: target |

**Explanation.** Every optimal prefix to `v` can combine with every tight continuation from `v` to MYC, so `C[v] × R[v]` counts complete shortest paths through `v`. If MYC is unreachable, the implementation returns infinite latency, zero paths, and no bottlenecks rather than treating zero-frequency nodes as bottlenecks.

**Limitations.** The linear DP work is `O(|V| + |E|)` with `O(|V| + |E|)` adjacency storage and `O(|V|)` DP tables; sorting bottleneck names adds `O(B log B)`. These complexity statements use the usual unit-cost arithmetic model, while Python integer counts can require more than constant-time arithmetic.

## Questions

### 1. Experimental results

**Result.** The minimum EGFR-to-MYC latency is **7.50 minutes**, there are **4 co-optimal paths**, and the bottleneck target genes are `['AKT1', 'PDK1', 'PIK3CA']`.

**Evidence.** The four paths combine two 2.5-minute prefixes with two 2.5-minute suffixes:

- Prefixes: `EGFR -> GAB1 -> PIK3CA` and `EGFR -> GRB2 -> SOS1 -> PIK3CA`
- Shared middle: `PIK3CA -> PDK1 -> AKT1`
- Suffixes: `AKT1 -> GSK3B -> MYC` or `AKT1 -> MTOR -> MYC`

![All EGFR-to-MYC pathways with edge latency labels](egfr_myc_network.png)

**What it shows:** The 18 nodes and 26 edges that lie on some EGFR-to-MYC path, including slower alternatives; arrows show direction and labels show minutes.

**Why it matters:** It places the four optimal combinations and their shared nodes in the surrounding network. Horizontal position follows dependency layers, not elapsed time.

![Complete EGFR-to-MYC network view](full_network.png)

**What it shows:** The complete synthetic network, including other sources, branches, and MYC downstream nodes.

**Why it matters:** It shows why a shortest-path bottleneck is not automatically a bottleneck for every possible route.

**Explanation.** PIK3CA, PDK1, and AKT1 lie on every shortest path but not on every possible path; for example, `EGFR -> JAK1 -> JAK2 -> STAT3 -> MYC` takes **8.8 minutes** and avoids all three.

**Limitations.** Bottleneck status is defined relative to the four shortest paths in this synthetic graph, not as a claim about real therapeutic targets.

### 2. Near-optimal signaling dynamics

**Result.** Counting paths with total latency at most `D[MYC] + delta` requires a latency-indexed state such as `H[v][ell]`, not only one shortest distance and one path count per node.

**Evidence.** The proposed state initializes `H[EGFR][0] = 1`, propagates accumulated latency in topological order, and sums states at MYC within the budget. Positive weights permit discarding prefixes that already exceed the budget; a shortest remaining distance can provide additional safe pruning.

**Explanation.** If two prefixes reach a node at **5.0** and **5.3** minutes and the remaining route costs **2.5** minutes, a total budget of **7.7** admits only the first; at **7.8**, both are eligible. A single shortest-path count has already discarded the second prefix, and increasing `EPSILON` cannot recover the missing latency distribution.

**Limitations.** This is a formulation, not an additional implemented solver. With exact 0.01-minute integer units and budget index `B`, dense latency-state DP takes `O(|E|B + |V|B)` time and `O(|V|B)` space; arbitrary real weights can produce exponentially many sparse accumulated costs, while quantization introduces boundary approximation.

### 3. Graph DP versus grid DP

**Result.** Both graph DP and grid DP require an order that solves every dependency before using it.

**Evidence.** In Smith-Waterman, cell `(i, j)` depends on `(i - 1, j)`, `(i, j - 1)`, and `(i - 1, j - 1)`, so increasing row and column loops provide an implicit topological order. In the arbitrary DAG, Kahn's algorithm constructs that order; reversing it supports successor-dependent quantities such as `R[v]`.

**Explanation.** Different valid topological orders produce the same mathematical result. Alphabetical names or initial in-degree values alone are not dependency schedules for an arbitrary DAG.

**Limitations.** The regular grid geometry available to Smith-Waterman is absent from a general DAG, so a matrix-loop order cannot be assumed.

### 4. Biological feedback loops

**Result.** A directed cycle prevents one complete DAG sweep: Kahn's algorithm exhausts its queue while cycle vertices remain, and the implementation raises `ValueError`.

**Evidence.** The cycle check compares the output-order length with the total node count, even if the cycle is outside the EGFR-to-MYC region. With strictly positive weights, deleting a positive-cost cycle from a walk cannot increase its latency, so a reachable shortest route can be chosen among simple paths.

**Explanation.** Positive cycles do not create the unbounded distance decreases associated with negative cycles. An unreachable target has infinite distance; Dijkstra's algorithm is an appropriate alternative for positive weights, after which exact shortest-path edges form an acyclic subgraph for counting.

**Limitations.** The DAG forward/reverse sweeps cannot finalize values under circular dependencies; using Dijkstra would be a different algorithmic path, not a change to the submitted DAG implementation.

## Validation

**Result.** All **11 tests** in [validate_dp.py](validate_dp.py) pass, and the supplied graph has **19 complete EGFR-to-MYC paths**, of which exact decimal summation identifies four minima at **7.5 minutes**.

**Evidence.** Tests cover unique paths, branching/merging and dead ends, obsolete-count replacement, floating-point ties, unreachable targets, cycle rejection, malformed and nonpositive/nonfinite inputs, source-equals-target, the earlier distance-only interface, 40 seeded small DAGs, and the supplied dataset under five shuffled row orders. Independent depth-first enumeration finds the four minima, their node intersection is `{AKT1, PDK1, PIK3CA}`, and per-node frequencies agree with `C[v] × R[v]`.

**Explanation.** Exhaustive enumeration is a validation oracle for these small graphs; it checks the scalable DP results without replacing the DP algorithm.

**Limitations.** The input contract is a nonempty DAG edge list with finite positive weights and unique ordered node pairs. The enumeration is not a scalable alternative. The final notebook was executed from a fresh kernel during assisted closeout.

## Code evolution and design choices

I kept forward and reverse calculations in shared DP helpers, added path multiplicity and bottleneck frequencies, and retained the earlier distance-only interfaces. The precision guard follows the assignment; near-optimal paths require a separate latency-state formulation. Input checks, unreachable-target handling, saved node tables, and exhaustive small-graph validation make the assumptions inspectable without replacing the linear DAG sweeps.

## AI assistance

OpenAI Codex assisted with code generation, explanations, network figures, validation, and README editing. I asked about the biological context, DP variables, bottlenecks, near-optimal paths, graph scheduling, and cycles; I remain responsible for the submitted implementation, results, and conclusions.
