# Studio 4 — Internet and APIs

[Back to course portfolio](../README.md)

**Course:** BIS/CBB 634 — Computational Methods for Informatics, Fall 2026  
**Author:** Liam Lian (xl758)

This folder contains a PubMed XML retrieval and abstract-processing pipeline and GitHub REST API queries for user metadata and repository star totals. Saved XML, text, CSV, and JSON files contain the **October 4, 2026** results. No figures are used in this README; the evidence is in the tables and saved outputs.

## Exercise 1 — PubMed

The pipeline retrieves records by PMID, extracts primary abstracts, flags missing data, and records term-level results for downstream literature review or cohort construction.

### 1a — Retrieval and metadata: PMID 34807729

**Result.** The saved EFetch response for PMID **34807729** contains a valid single PubMed article with structured citation, indexing, and history metadata.

**Evidence.** The response was fetched on **October 4, 2026** and saved as [`pubmed-34807729.xml`](pubmed-34807729.xml). It contains **8,518 Unicode characters**; XML parsing succeeded; the citation PMID matches 34807729; and the root is `PubmedArticleSet` with one `PubmedArticle`. The article branches into `MedlineCitation` and `PubmedData`.

| Category | Observed evidence |
| --- | --- |
| Identifiers | `MedlineCitation/PMID` and `PubmedData/ArticleIdList` contain 34807729. DOI `10.1089/omi.2021.0155` occurs in `ELocationID` and `ArticleIdList`. |
| Bibliographic metadata | The article includes title, journal, volume 25, issue 12, pages 770–781, language `eng`, publication types, and electronic publication date 2021-11-22. The journal is *Omics : a journal of integrative biology*. |
| Authors and affiliations | Four authors and their affiliations are present; one author has an ORCID. |
| Abstract | One unstructured `AbstractText` has no `Label`, `NlmCategory`, or nested child elements. |
| Indexing and keywords | `MeshHeadingList` has 11 headings, including COVID-19, Cytokine Release Syndrome, and Models, Theoretical. `KeywordList` has six keywords, including biochemical systems theory and biomarkers. `ChemicalList` contains Cytokines and Nitric Oxide. |
| Funding and history | No `GrantList` or `Grant` elements are present. `DateCompleted`, `DateRevised`, and `PubmedData/History` describe record processing/indexing dates. |

**Explanation.** [`pubmed.py`](pubmed.py) sends `db=pubmed`, the PMID, and `retmode=xml` to NCBI EFetch, validates positive integer identifiers, uses a 30-second timeout, calls `raise_for_status()`, and decodes the response as UTF-8.

**Limitations.** Missing grant elements do not establish that the study had no funding. Record-processing dates are not publication dates, and the saved response is a snapshot of PubMed metadata.

### 1b — Abstract parsing

**Result.** The parser returns the primary abstract as plain text while preserving section order, source labels, nested text, and blank-line separation.

**Evidence.** `extract_abstract(xml_payload)` in [`pubmed.py`](pubmed.py) uses `xml.etree.ElementTree`. It joins `section.itertext()` rather than `.text`, prefixes the source `Label`, returns an empty string when no abstract exists, raises `ParseError` for malformed XML, and rejects multi-record payloads with `ValueError`.

| PMID | Observed structure | Saved output |
| --- | --- | --- |
| 34807729 | One `AbstractText`; no label or child tags | [Complete abstract](abstract-34807729.txt) |
| 32299786 | Five labeled blocks: BACKGROUND, AIM, METHOD, RESULTS, CONCLUSION; each also has `NlmCategory`; no child tags | [Complete abstract](abstract-32299786.txt) |

**Explanation.** The parser uses the source `Label` (for example, AIM) rather than replacing it with `NlmCategory` (OBJECTIVE). The same loop handles both a single-block abstract and a five-block abstract, and `itertext()` retains nested inline text and trailing text that `.text` alone would miss.

**Limitations.** The two real examples contain no inline child tags, so nested italics, subscript, trailing text, and an escaped ampersand are covered by a synthetic fixture rather than by the real records. The parser targets the primary article/book abstract, not translated `OtherAbstract` content.

### 1c — Pipeline execution and term identification

**Result.** The **October 4, 2026** network run processed the nine assigned PMIDs and saved [`pubmed-results.csv`](pubmed-results.csv). Eight records had a non-empty primary abstract. PMID **41916485** matched the requested record but had no non-empty primary abstract, so both term fields are `N/A`.

**Evidence.** [`pubmed_pipeline.py`](pubmed_pipeline.py) writes `PMID`, `Status`, `chemokines`, `COVID-19`, and `Details`; it uses case-insensitive literal substring matching and waits **0.4 seconds** between completed requests.

| PMID | Status | chemokines | COVID-19 | Details |
| --- | --- | --- | --- | --- |
| 34807729 | OK | Yes | Yes | |
| 21943025 | OK | No | No | |
| 33980688 | OK | Yes | Yes | |
| 32299786 | OK | Yes | No | |
| 20725509 | OK | No | No | |
| 41916485 | No abstract | N/A | N/A | No non-empty primary abstract |
| 17245822 | OK | No | No | |
| 31842501 | OK | No | No | |
| 35064122 | OK | No | Yes | |

**Explanation.** `N/A` distinguishes an unavailable abstract from a completed negative term check; `No` means an available abstract did not contain the literal term.

**Limitations.** The network run is a snapshot. Offline tests covered request failure, malformed XML, an empty record set, a missing abstract, and a mismatched PMID; those cases were not observed in the nine-record live run.

### 1d — Missing-abstract audit: PMID 41916485

**Result.** PMID **41916485** has article metadata but no `Abstract` or `AbstractText` element in the returned PubMed record.

**Evidence.** The saved [raw XML](pubmed-41916485.xml) and [readable XML](pubmed-41916485-readable.xml) contain title, authors, affiliations, journal information, and dates but no abstract element. `validate_abstract.py` independently checks saved PMID identities, labels, section order, exact extracted text, missing/empty abstracts, malformed XML, and multi-record rejection.

**Explanation.** The missing-abstract result is absent data in the returned record, not evidence that the parser missed another abstract structure. The batch records `No abstract` and `N/A` and continues to the next PMID.

**Limitations.** The record does not establish whether the publisher provides an abstract. The validation is relative to the saved XML snapshots, not the publisher's full text.

### Exercise 1 — Code evolution and design choices

I separated network retrieval, XML interpretation, and batch term checks so saved records can be inspected without another request. I retained source labels, missing-data distinctions, and the conservative 0.4-second delay; detailed implementation and fixtures remain in the scripts.

### Exercise 1 — AI assistance

OpenAI Codex assisted with the Python functions, batch script, tests, and README editing. I reviewed the saved records and missing-abstract case, selected the interpretations, and remain responsible for the final code and conclusions.

## Exercise 2 — RESTful API

**API request date:** **October 4, 2026 (UTC)**. The profile fields, repository count, and star total below are point-in-time results from that run.

### 2a — Profile query

**Result.** `GET /users/{username}` returns JSON with `public_repos` and `created_at`; it does not provide a total star count.

**Evidence.** [`github_profile.py`](github_profile.py) accepts a username, sends a custom `User-Agent`, and saved the profile and response headers in [`github-profile.json`](github-profile.json). For `ramcdougal`, the response was:

| Username | Public repositories | Account created (UTC) |
| --- | ---: | --- |
| ramcdougal | 45 | 2014-02-13T03:10:45Z |

**Explanation.** The profile endpoint answers the repository-count and account-creation questions directly; total stars require a second endpoint and aggregation.

**Limitations.** These fields describe the October 4, 2026 response and may change.

### 2b — Repository stargazer aggregation

**Result.** The October 4, 2026 aggregation returned **45 public repositories** and **29 total stars** for `ramcdougal`.

**Evidence.** [`github_repositories.py`](github_repositories.py) requests `GET /users/{username}/repos`, follows the HTTP `Link` header, and uses `per_page=30`. The saved run returned pages of **30** and **15** records; all 45 repository IDs were unique, owners matched the requested account, records were public, the count matched `public_repos`, and the final response had no next-page link. The complete data and request headers are in [`github-results.json`](github-results.json).

| Username | Public repositories | Account created (UTC) | Total stars |
| --- | ---: | --- | ---: |
| ramcdougal | 45 | 2014-02-13T03:10:45Z | 29 |

**Explanation.** The total is the sum of each repository's `stargazers_count`, so it measures stars received by owned public repositories, including owned public forks, rather than repositories starred by the user.

**Limitations.** Separate profile and repository requests are not an atomic snapshot if repositories change during pagination. The script stops on a count mismatch, duplicate ID, unexpected owner/visibility, or a repeated next-page URL instead of reporting a potentially incomplete total.

### 2c — Rate-limit and edge-case audit

**Result.** The live run did not exhaust GitHub's unauthenticated primary limit.

**Evidence.** The run made one profile request and two repository requests; the observed headers were:

| Request | X-RateLimit-Limit | X-RateLimit-Remaining |
| --- | ---: | ---: |
| Profile | 60 | 58 |
| Repository page 1 | 60 | 57 |
| Repository page 2 | 60 | 56 |

An offline simulation verified that no second request is made after a zero-budget response.

**Explanation.** The script checks the reported budget before requesting another page and stops with the reset timestamp when the remaining value is zero. A production extension could save progress, honor `X-RateLimit-Reset` and `Retry-After`, and use bounded backoff for secondary limits.

**Limitations.** Automatic waiting, retries, and resumption are not implemented; the current script propagates HTTP errors and stops when quota is exhausted.

### Exercise 2 — Code evolution and design choices

I kept the profile query and repository aggregation separate because the API exposes different fields at those endpoints. I chose `per_page=30` to exercise the observed two-page response and retained explicit ID, owner, visibility, and count checks; the scripts contain the pagination and quota logic.

### Exercise 2 — AI assistance

OpenAI Codex assisted with the profile and repository scripts, saved-output checks, rate-limit interpretation, and README editing. I selected the aggregation and validation choices, reviewed the October 4 results, and remain responsible for the final work and its limitations.
