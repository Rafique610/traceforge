# Response to the Assignment 3 supervisor feedback (D4)

Status: 5 Dec 2026. Rubric rows A1 and B3. Point numbering ¶1–¶13 follows
`docs/research/a4-requirements-traceability.md` (rows R1–R13).

## 1. Supervisor evidence reused from Assignment 3

The group has received no further supervisor response since the Assignment 3 feedback. This document
therefore reuses the same supervisor communication that was submitted with Assignment 3 (email from
Akhtar Jamil to Ruhan, 18 November 2026). The files were copied byte for byte from
`Assignment_3_TraceForge/Evidence/` into [`evidence/`](evidence/); the images were not edited. Copy
verified by equal SHA-256 of source and copy on 5 Dec 2026.

| File | SHA-256 |
|---|---|
| [`evidence/Supervisor_Email_Response.txt`](evidence/Supervisor_Email_Response.txt) | `8f2c9dcf68c06687b03e95ef15d862c744572dc55a119f8461cdf481d4329a23` |
| [`evidence/Supervisor_Email_Screenshot.png`](evidence/Supervisor_Email_Screenshot.png) | `a27950f605b7cec1c05e8bf20054cdd2915d78e6758086775905275d445b35e7` |
| [`evidence/Supervisor_Email_Screenshot_ORIGINAL.png`](evidence/Supervisor_Email_Screenshot_ORIGINAL.png) | `04f9ba53c4faf6f2279a92b373a650a2402eff5044157644c800eddea733b045` |
| [`evidence/Supervisor_Email_Screenshot_HIGHLIGHTED.png`](evidence/Supervisor_Email_Screenshot_HIGHLIGHTED.png) | `00af38125580a4f040165be9de428659251b5308d1fd80bb515861ecbc6fdf83` |
| [`evidence/Track_Declaration.txt`](evidence/Track_Declaration.txt) | `1689d1bfba70f698405989b0d84afa23723540f1f99d04d90da511af251fe963` |

The email text file also records a note from the group that the supervisor verbally approved continuing
with the revised A3 proposal; that verbal approval is not a written document.

## 2. Point-by-point response

Supervisor points are paraphrased from `evidence/Supervisor_Email_Response.txt`.

| ¶ | Supervisor point (paraphrased) | How D4 addresses it | Evidence |
|---|---|---|---|
| 1 | Narrow the scope: limit the first implementation to configuration and application-code failures in a controlled Docker environment. | Only configuration and application-code faults are repaired. Infrastructure faults appear only as read-only evidence and must end in `runtime_dependency` abstention, tested by 10 runtime controls. | `docs/ARCHITECTURE.md` (Revised architecture, "Out of scope by design"); `datasets/tf-a4/v1.1/README.md` (Composition) |
| 2 | Justify multiple agents or use a single tool-calling agent with a structured workflow. | A single agent with a fixed, structured workflow and typed read-only tools; no multi-agent orchestration. | `docs/ARCHITECTURE.md` (Revised architecture); `docs/d4/paper/TraceForge_Paper.pdf` |
| 3 | Explain how the dependency graph is built, how evidence links to code entities, and how files/functions are ranked. | Typed knowledge graph (AST symbols, imports, calls, config reads/declarations, Compose service edges, test coverage, with provenance and confidence per edge); evidence anchors (frames, config keys, failing tests) and semantic anchors start a bounded graph walk; hierarchical narrowing and a documented evidence-based ranking. Component ablations measure each stage. | `docs/ARCHITECTURE.md` (Revised architecture, stage table and diagram); `docs/d4/EVALUATION_REPORT.md` §3.1–3.2; `results/a4_retrieval/v1.1/summary.md` |
| 4 | Isolate the effects of graph retrieval and iterative test feedback. | 2×2 design (graph ON/OFF × feedback ON/OFF) with paired exact McNemar tests and an interaction estimate. The 2×2 is incomplete (G1 132, G0 123, L1 92, L0 48 of 132 case-runs); no comparison is significant on the shared cases. | `docs/d4/EVALUATION_REPORT.md` §3.4; `docs/d4/paper/TraceForge_Paper.pdf` |
| 5 | At least 50 labelled examples per implemented AI component, varied causes, baselines. | TF-A4 v1.1, frozen: retrieval 106, diagnosis/abstention 132, repair 106 test cases, plus a separate 20-case dev split; four retrieval baselines compared. | `datasets/tf-a4/v1.1/README.md`; `docs/d4/EVALUATION_REPORT.md` §1, §3.1; `results/a4_retrieval/v1.1/summary.md` |
| 6 | Clarify SWE-bench/BugsInPy: they are code-repair datasets and do not represent infrastructure/configuration failures; separate datasets per category. | D4 results are reported on TF-A4 v1.1 only, by case block (fault, missing evidence, access boundary, runtime, insufficient evidence). SWE-bench and BugsInPy are cited as related work; no BugsInPy result is reported or pooled with TF-A4. | `datasets/tf-a4/v1.1/README.md`; `docs/d4/EVALUATION_REPORT.md` §1; `docs/d4/paper/TraceForge_Paper.pdf` (related work) |
| 7 | Establish the actual root cause, not just an error message; include similar-symptom and insufficient-evidence cases. | Ground truth is the injected fault (gold files/symbols/config keys) checked by reproducer and hidden regression tests; similar-symptom pairs are tagged; 10 insufficient-evidence controls, 3 missing-evidence and 3 access-boundary cases are scored separately. | `datasets/tf-a4/v1.1/README.md`; `docs/d4/EVALUATION_REPORT.md` §1, §4.3 |
| 8 | Focus on patch generation and isolated validation; exclude production deployment and recovery; keep the approval mechanism. | Patches are verified in a Docker sandbox; nothing is deployed automatically; approve/reject is bound to the report and diff SHA-256. | `docs/ARCHITECTURE.md` (Revised architecture, Safeguards) |
| 9 | Do not rely only on tests generated by the repairing LLM; use predefined regression tests, failure reproduction, independent validation. | Each case has a predefined reproducer (red 3 of 3 before the fix) and a hidden regression suite run once and never shown to the model. | `datasets/tf-a4/v1.1/README.md` (Validation); `docs/d4/EVALUATION_REPORT.md` §1 |
| 10 | Defer Mixture-of-Experts and SSD expert offloading; use a reliable coding model. | Deferred. One hosted model (zai-org/GLM-5.3-Flash) is evaluated. | `docs/d4/EVALUATION_REPORT.md` §7; `docs/d4/paper/TraceForge_Paper.pdf` |
| 11 | Prioritise one complete workflow: detection, evidence, root cause, retrieval, patch, sandbox testing, evidence-based report. | The revised architecture sits in the product's single path: incident → evidence → retrieval → diagnosis/abstention → patch → sandbox → hidden suite → hash-bound review. | `docs/ARCHITECTURE.md` (Revised architecture diagram) |
| 12 | Divide work clearly between A3 and A4; A3 ≈40–45 % with a working end-to-end system and initial evaluation. | A3 delivered the end-to-end spine and initial evaluation; A4 adds the revised retrieval, the TF-A4 v1.1 benchmark and the extensive evaluation. | `docs/research/a4-requirements-traceability.md` (R12); `docs/d4/EVALUATION_REPORT.md` |
| 13 | Complete proposal structure: group details, track, 10–15 verified references, alternatives, costs, business model, responsibilities. | Track and group are declared (`evidence/Track_Declaration.txt`); the paper has 16 references and compares alternatives; cost per case is measured; the pitch covers the business side. | `docs/d4/paper/TraceForge_Paper.pdf`; `docs/d4/EVALUATION_REPORT.md` §7; `docs/d4/pitch/TraceForge_Pitch.pdf` |

## 3. Scope change: revised retrieval architecture

The final D4 product uses a revised, evidence-anchored hybrid retrieval architecture (semantic anchor
discovery, graph-guided retrieval, hierarchical narrowing, evidence-based ranking) in place of the A3
retriever. This is a justified scope change: on the 106 ordinary cases of the frozen TF-A4 v1.1 test split
the hybrid retriever reaches R@10 0.745 against 0.566 for BM25 (condition A), and the single-component
ablations attribute the gain to the evidence-anchored graph walk (`results/a4_retrieval/v1.1/summary.md`;
`docs/d4/EVALUATION_REPORT.md` §3.1–3.2). End to end, no significant effect on verified repair was found
(§3.4).

**No written supervisor approval of this scope change exists.** The only supervisor communication on file
is the A3 email of 18 November 2026 reused above, which predates the revised architecture. Approval is not
claimed.
