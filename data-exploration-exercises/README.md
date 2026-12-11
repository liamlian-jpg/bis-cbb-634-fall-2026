# Data exploration 2 — PubMed embeddings and PCA

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026  
**Author:** Liam Lian (xl758)

This folder contains two analyses: exploration of instructor-provided 2023 PubMed embeddings and a configurable 2025 retrieval, SPECTER embedding, and PCA pipeline. The maintained source is [data-exploration.ipynb](data-exploration.ipynb); saved figures, search records, metadata, and manifests provide the evidence below.

## Code and outputs

- [2025 search record](pubmed_search_2025.json)
- [2025 interactive 3D plot](part2-2025-pca-3d.html)
- Six component-pair figures linked in the relevant sections below

Course inputs such as `papers.json` and `embeddings.db` are obtained from Canvas and remain local. The saved run used Python packages including PyTorch 2.14.1, Transformers 5.20.1, and scikit-learn 1.6.1. The default configuration uses 2025, `Alzheimer's disease` and `Cancer`, 1,000 results per query, publication-date sorting, retrieval batches of 100, embedding batches of 8, and a 512-token input limit.

`MODEL_REVISION="main"` is a moving model reference. The manifest checks the metadata hash and declared settings, but does not establish bitwise reproducibility across model updates, software versions, or hardware. PubMed also changes over time, so the saved search record identifies the sample used here.

## Part 1 — In-class high-dimensional data exploration

### 1. Load and align data

**Result.** The 2023 data contain **1,995 papers**: 995 labeled `Alzheimers`, 995 labeled `Cancer`, and 5 labeled `Both`. The aligned embedding matrix has shape **`(1995, 768)`**.

**Evidence.** The supplied JSON is keyed by PMID and contains titles, abstract sections, and query labels; the shelf maps the same PMIDs to 768-dimensional NumPy vectors. The notebook checks that the PMID sets match and uses one ordered list for vectors and labels.

**Explanation.** PMID alignment prevents independent file-iteration order from pairing a paper with the wrong vector or label.

**Limitations.** This result describes the instructor-provided 2023 snapshot and the supplied embedding shelf; it does not establish how the vectors would change under a different model or preprocessing choice.

### 2. PCA and explained variance

**Result.** PCA was fit with three components on centered embeddings, without additional feature standardization or L2 normalization. Query labels were not used to fit the axes.

| Component | Explained variance |
| --- | ---: |
| PC0 | 16.62% |
| PC1 | 6.79% |
| PC2 | 4.53% |
| Combined | **27.95%** |

**Evidence.** The notebook fits `PCA(n_components=3)` and records the component ratios; totals use unrounded ratios and can differ from sums of displayed percentages.

**Explanation.** The first three components retain 27.95% of total variance, leaving approximately 72.05% in omitted directions. The axes maximize variance rather than label separation.

**Limitations.** Explained variance is not the percentage of scientific meaning preserved and does not identify the intrinsic dimensionality of document semantics.

### 3. Visual separation and overlap

![2023 papers projected onto PC0 and PC1](part1-pc0-pc1.png)

**What it shows:** The 2023 papers projected onto PC0 and PC1, with query membership encoded by color.
**Why it matters:** It shows the clearest two-dimensional view of the broad separation along PC0.

![2023 papers projected onto PC0 and PC2](part1-pc0-pc2.png)

**What it shows:** The same PCA fit viewed along PC0 and PC2.
**Why it matters:** It tests whether the PC0 separation persists with a different secondary direction.

![2023 papers projected onto PC1 and PC2](part1-pc1-pc2.png)

**What it shows:** The PC1-versus-PC2 projection of the same papers.
**Why it matters:** The greater overlap here shows that PC1 and PC2 separate the query labels less clearly than PC0.

**Result.** The interactive three-dimensional view has a broadly heart-shaped or cashew-shaped outline, with the two query groups occupying different sides but not forming a perfect boundary. The clearest visual separation is along **PC0**; the PC1-versus-PC2 view has more overlap.

**Evidence.** Cancer-labeled papers occur among points from the Alzheimer's query group, and the three panels above use the same PCA fit. Green diamonds identify `Both`.

**Explanation.** PCA is unsupervised, so the axes are not optimized to separate the query labels. Shared biological topics, similar methods, and common terminology are plausible reasons for mixing, but the plots do not establish a specific mechanism.

**Limitations.** The heart/cashew description depends on viewing angle. `Cancer` is a retrieval label, not a claim that every paper is primarily about cancer, and visual proximity alone does not establish a biological connection.

### 4. Candidate outliers

**Result.** No point was clearly detached from the overall first-three-component shape. Two Cancer-labeled papers were inspected because they appear among the Alzheimer's-query papers.

| PMID | Title | Inspection context |
| --- | --- | --- |
| [37978295](https://pubmed.ncbi.nlm.nih.gov/37978295/) | GDF11 slows excitatory neuronal senescence and brain ageing by repressing p21. | The supplied abstract focuses on neuronal senescence, brain aging, and cognition. |
| [37972804](https://pubmed.ncbi.nlm.nih.gov/37972804/) | Neuron navigators: A novel frontier with physiological and pathological implications. | The supplied abstract discusses neuronal functions and pathological contexts, including neurodegenerative disorders and cancers. |

**Evidence.** The candidate titles and inspection contexts come from the supplied paper records and abstracts.

**Explanation.** These papers are unusual relative to their query group's main distribution, while their text makes proximity to neuroscience-related papers plausible.

**Limitations.** No formal anomaly threshold or analysis in the original 768-dimensional space was performed. The first paper's Cancer retrieval label cannot be explained conclusively from its abstract alone.

### 5. Cosine similarity and PCA geometry

**Result.** Cosine similarity compares direction independently of vector length, whereas ordinary PCA maximizes variance in centered coordinates and minimizes squared Euclidean reconstruction error.

**Evidence.** For unit-normalized vectors, squared Euclidean distance equals `2 * (1 - cosine_similarity)`. The notebook uses the original embeddings and does not run a normalized-versus-unnormalized experiment.

**Explanation.** Length variation can influence PCA axes even when vectors have similar directions, and projection discards dimensions. Therefore, nearby points in a PCA plot need not have high cosine similarity in the original space.

**Limitations.** The metric mismatch is a methodological limitation, not a measured explanation for a particular cluster in these results.

## Part 2 — End-to-end ingestion and embedding pipeline

### 1. Ingestion and retrieval

**Result.** The two 2025 query sets overlap at **3 PMIDs**, giving **1,997 unique papers** rather than 2,000 distinct papers. The saved run contains 997 `Alzheimers` records, 997 `Cancer` records, and 3 `Both` records; all have titles, while **124 have no abstract text** and are retained with title-only input.

**Evidence.** ESearch uses publication dates from January 1 through December 31, 2025, publication-date sorting, and 1,000 results per query. EFetch retrieves batches of 100 with a 0.4-second pause; metadata is saved in `papers_2025.json` and search settings and selected PMIDs in [`pubmed_search_2025.json`](pubmed_search_2025.json). The recorded retrieval timestamp is **October 16, 2026**.

**Explanation.** The date-ordered retrieval is a selected sample rather than a random sample. Title-only records remain in the pipeline instead of being silently dropped.

**Limitations.** Missing abstracts remove later text from the model input. PubMed results can change over time, so the saved search record is the reproducibility reference for this run.

### 2. SPECTER embeddings

**Result.** The local `embeddings_2025` shelf contains **1,997 finite float32 vectors**, each of shape **`(768,)`**. The saved run reports `mps:0`; the notebook output reports 1,997 already saved and zero remaining on rerun.

**Evidence.** The pipeline uses `allenai/specter`, evaluation mode, `torch.inference_mode()`, title plus abstract text, and persistent batch storage. Inputs are truncated to 512 tokens including special tokens, and each batch is checked before saving.

**Explanation.** Persistent vectors allow the later PCA stage to reuse completed embedding work, and reruns skip PMIDs already present in the shelf.

**Limitations.** The rerun output documents reuse, not a second complete inference run. A moving model reference, software versions, hardware, and shelf backend can affect reproducibility.

### 3. PCA execution and 2025 visualization

**Result.** The reloaded 2025 vectors produce a projected matrix of shape **`(1997, 3)`** using `PCA(n_components=3, svd_solver="full")`.

| Component | Explained variance |
| --- | ---: |
| PC0 | 16.85% |
| PC1 | 7.19% |
| PC2 | 4.45% |
| Combined | **28.48%** |

![2025 papers projected onto PC0 and PC1](part2-2025-pc0-pc1.png)

**What it shows:** The 2025 papers projected onto PC0 and PC1.
**Why it matters:** It provides the clearest two-dimensional view of the query arrangement along PC0.

![2025 papers projected onto PC0 and PC2](part2-2025-pc0-pc2.png)

**What it shows:** The 2025 PC0-versus-PC2 projection.
**Why it matters:** It checks the visible PC0 separation against another secondary component.

![2025 papers projected onto PC1 and PC2](part2-2025-pc1-pc2.png)

**What it shows:** The 2025 PC1-versus-PC2 projection.
**Why it matters:** It makes overlap away from PC0 visible and prevents overreading a single view.

**Evidence.** The component ratios and projected shape are saved in the notebook outputs; the interactive 3D version is [`part2-2025-pca-3d.html`](part2-2025-pca-3d.html).

**Explanation.** The full SVD solver is an implementation choice. The first three components retain 28.48% of variance, close to the 2023 value of 27.95%.

**Limitations.** Three components retain only part of the embedding variation, and the 2025 axes are not a shared coordinate system with the separately fitted 2023 axes.

### 4. Pipeline staging

**Result.** Separating ingestion, embedding generation, and visualization lets later analysis reuse saved data without repeating earlier retrieval or Transformer inference.

**Evidence.** The pipeline saves search metadata, paper metadata, embeddings, and a manifest; PMID checks and declared settings are used when data are reloaded.

**Explanation.** Staging supports inspection and recovery after interruption, while changing a plot does not require another PubMed query or embedding run.

**Limitations.** The trade-offs are extra files, disk I/O, and responsibility for keeping metadata, vectors, and model settings aligned. The pipeline can leave a saved vector stale after a changed abstract or model setting.

### 5. Comparison with 2023

**Result.** The 2023 and 2025 plots have qualitatively similar three-dimensional outlines and query arrangements. In both years, the clearest separation is along **PC0**, while PC1-versus-PC2 views show more overlap. Combined explained variance is **28.48% in 2025 versus 27.95% in 2023**, a difference of approximately **0.53 percentage points**.

**Evidence.** These values come from the two separately fitted PCA runs and their component-pair plots.

**Explanation.** The similar visual pattern is consistent with the two retrieval samples sharing broad structure, but PCA is descriptive and the axes are fitted independently.

**Limitations.** The comparison does not establish identical distributions. Camera angle, retrieval, input completeness, preprocessing, and the unreconstructed 2023 acquisition procedure can affect the result.

### 6. What is lost when reducing 768 dimensions?

**Result.** A three-component plot discards coordinates along the other **765 principal directions**.

**Evidence.** The embedding vectors have 768 dimensions and the plotted matrix has three columns.

**Explanation.** Papers that differ in omitted directions can overlap in the plot; potentially lost distinctions include methods, study populations, mechanisms, local neighborhoods, and small subgroups. PCA is linear and does not unfold a curved semantic structure.

**Limitations.** Low variance does not imply low scientific importance, and retaining about 28% of variance is not equivalent to retaining about 28% of meaning. The plots support exploration rather than a complete representation of document relationships.

### 7. Separation, overlap, and possible explanations

**Result.** The visual comparison suggests broad separation with some mixing, not a perfect boundary.

**Evidence.** The 2023 and 2025 component-pair plots show query-group overlap; the 2023 inspection includes Cancer-labeled papers within the Alzheimer's-query distribution.

**Explanation.** Shared cellular processes, neuroscience-related topics, similar methods, and common terminology could make texts similar across disease searches.

**Limitations.** These are hypotheses, not mechanisms demonstrated by the 2025 analysis. No separate inspection of 2025 overlap papers was documented; the 2023 examples are contextual illustrations, not evidence for the 2025 points. `Both` means membership in both retrieved PMID lists and does not require geometric midpoint placement.

### 8. Incomplete abstracts, section titles, and terminology

**Result.** **124** papers use title-only input, and the pipeline sends section bodies rather than section headings to SPECTER. Inputs can lose later content at the **512-token** limit.

**Evidence.** `get_abstract()` concatenates nonempty section bodies in order, while the saved 2025 metadata records the 124 papers without abstract text.

**Explanation.** Missing sections can remove methods or results that distinguish papers from their background. Iterating over every `AbstractText` avoids a fixed heading vocabulary, but concatenation removes explicit heading cues. Specialized terms can use more tokens while also carrying topic information.

**Limitations.** The plot cannot identify which missing section, abbreviation, tokenization choice, or context loss caused a particular point's position, and none of these factors necessarily creates an outlier.

### 9. Scaling to two million papers

**Result.** Two million 768-dimensional float32 vectors require approximately **6.14 GB (5.72 GiB)** for numeric values alone, before metadata, Python objects, matrix copies, and PCA workspace.

**Evidence.** No two-million-paper benchmark was run. The current pipeline loads all vectors for PCA, while the proposed redesign separates queryable metadata from block-readable numerical arrays, keeps an explicit PMID-to-row mapping, and persists processing status and model/text versions.

**Explanation.** Retrieval is constrained by API limits and networking, inference by model throughput, and analysis by memory, linear algebra, and disk access. Incremental vector blocks and an incremental analysis method would reduce all-at-once memory pressure; a vector-search index is needed only for fast nearest-neighbor retrieval, not automatically for PCA.

**Limitations.** The redesign is proposed, not implemented or benchmarked, so no dominant bottleneck is claimed for a two-million-paper workload.

## Code evolution and design choices

I aligned embeddings by PMID, separated retrieval, inference, and visualization, and used persistent storage so completed work could be reused. I centralized year, query terms, and related settings, and added the interactive 3D and PMID-based inspection views. These choices improve traceability and reuse but require version alignment; the completed run uses the original 2025 query pair, and other configurations were not evaluated as full experiments.

## AI assistance

OpenAI Codex assisted with code generation, debugging, notebook organization, README editing, and discussion of PCA geometry, cosine similarity, candidate outliers, and memory constraints. I ran the notebook, checked the 1,997 embeddings and validation outputs, explored the interactive plots, selected the two 2023 paper examples, and remain responsible for the observations and limitations.
