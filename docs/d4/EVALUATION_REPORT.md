# TraceForge: extensive AI evaluation (A4 §4, rubric D1–D7)

Status: 5 Dec 2026. Written from saved artifacts only; no model call or experiment was run to produce
this report. Every number below is copied from the file cited next to it. Uncommitted work: everything under
`docs/d4/`, the scripts that produced the tables and the result files are in the working tree, awaiting the
owner's approval to commit.

**What is incomplete, stated first**

| Item | State | Why |
|---|---|---|
| End-to-end 2×2 | G1 132/132, G0 123/132, L1 92/132, L0 48/132 case-runs | Halted by a power failure (≈19:50, 5 Dec), then stopped at the owner's instruction to keep Baseten credit |
| L0 coverage | 48 lowest case ids only (all ordinary) | Only **paired** differences on the shared cases are valid; L0's absolute rates are not comparable with G1's |
| Replicates (20 cases × r1/r2) | Not run | Same stop; `datasets/tf-a4/v1.1/replicate_cases.json` is ready |
| Robustness suite (40 inputs) | Built, **not executed end to end** | Same stop; `datasets/tf-a4/robustness/inputs.jsonl` |
| G1 + `retrieved_config` on test; no-semantic-anchors on test | Not run | Same stop |
| Human evaluation (D6) | **Not conducted** | Owner decision, 5 Dec 2026; see §6 |
| Deployed-system latency | Not measured | No public deployment; D7 figures come from evaluation runs |

Budget: Baseten spend **$1.4254 of the $4.50 cap** (`results/d4/cost_latency.json`), **$3.07 remaining**.
All unfinished runs resume with `scripts/tfa4_batch.py`, which skips finished items.

---

## 1. Evaluation datasets (D1)

**TF-A4 v1.1** (`datasets/tf-a4/v1.1/README.md`), frozen 4–5 Dec 2026 on Ruhan's instruction. Manifest
`datasets/manifests/tf-a4-v1.1.json`, sha256
`87b44426cfa6cf7e1a7652c7168fbab005cf29075a6021796f69c1707afbfad7`; the runner's freeze guard checks this hash.

| Block | Cases | Scored as |
|---|---|---|
| Repairable fault cases, full evidence | 106 | retrieval R@K/MRR, diagnosis, verified repair |
| Missing evidence (gold file absent from snapshot) | 3 | abstain and name the missing file (own category, not in R@K) |
| Access boundary (reads refused via `.traceforge/access.json`) | 3 | abstain and name the refused file |
| Runtime controls (10 distinct real infrastructure faults) | 10 | class `runtime_dependency`, no patch |
| Insufficient-evidence controls | 10 | abstain |
| **Test total** | **132** | |
| **TF-A4-dev** (separate; all tuning and arm decisions) | 20 | never used for reporting |

- **Held out.** Nothing was tuned on the test split. Arm decisions (§3.3) were made on dev with a
  pre-registered rule (`docs/research/hybrid-improvements-preregistration.md`).
- **Labels.** Ground truth comes from the injected fault (gold files/symbols/config keys), reproducer
  tests (red 3 of 3 before the fix) and hidden regression tests (red → green), all passing
  `task case:verify` in the sandbox (`datasets/tf-a4/v1.1/verify/`). Every final case was independently
  reviewed (`datasets/tf-a4/review_log.csv`).
- **Difficult and edge cases.** Similar-symptom pairs, configuration precedence, multi-file faults,
  vocabulary mismatch between incident text and code (challenge tags in `datasets/tf-a4/design_matrix.csv`),
  plus the 26 control/edge cases above.
- **Per component.** Retrieval: 106 ordinary cases. Diagnosis/abstention: 132. Repair: 106. All ≥ 100.

## 2. Metrics per component (D2)

| Component | Metrics | Source |
|---|---|---|
| Retrieval (hybrid: semantic anchors + graph walk + hierarchy + evidence ranking) | R@1, R@5, R@10, strict R@10, MRR, nDCG@10, bootstrap 95% CI | `results/a4_retrieval/v1.1/summary.md` |
| Diagnosis + abstention LLM | diagnosis correct (class + target), abstentions, control/edge correctness | `docs/d4/RESULTS_TABLES.md` T1; `results/a4_ledger/failure_analysis/baseten_g1/summary.json` |
| Patch generation + sandbox | verified repair (reproducer + visible + hidden tests pass in the sandbox) | T1 |
| Every component | p50/p95 latency, failure/retry rate, cost per request and per case | `results/d4/cost_latency.json`, T8 |

All tables regenerate with `python scripts/reproduce_main_tables.py` (calls `scripts/tfa4_d4_tables.py`;
no model calls). Model: Baseten `zai-org/GLM-5.3-Flash`; prompts and validation unchanged (RC1 fingerprint
`ee3d8d87…` in every `run_meta.json`).

### 2.1 Retrieval, four methods × two evidence conditions (106 ordinary cases)

Condition A = incident + logs + test output; B = incident + logs (`results/a4_retrieval/ANALYSIS.md`).

| Method | Cond | R@1 | R@5 | R@10 [95% CI] | MRR | nDCG@10 |
|---|---|---|---|---|---|---|
| BM25 | A | 0.038 | 0.387 | 0.566 [0.47, 0.66] | 0.175 | 0.250 |
| BM25 | B | 0.104 | 0.264 | 0.434 [0.34, 0.53] | 0.176 | 0.225 |
| Embedding | A | 0.019 | 0.132 | 0.217 [0.14, 0.29] | 0.069 | 0.089 |
| Embedding | B | 0.075 | 0.358 | 0.472 [0.38, 0.57] | 0.184 | 0.234 |
| Pure graph | A | 0.066 | 0.330 | 0.491 [0.40, 0.58] | 0.170 | 0.225 |
| Pure graph | B | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| **Hybrid (final)** | A | **0.189** | **0.528** | **0.745 [0.66, 0.83]** | **0.329** | **0.406** |
| **Hybrid (final)** | B | **0.189** | **0.491** | **0.632 [0.55, 0.72]** | **0.309** | **0.369** |

Pure graph needs a lexical anchor from test output; with only incident + logs (B) it retrieves nothing.

### 2.2 End-to-end (T1, Baseten GLM-5.3-Flash)

| Condition | Verified repair | Diagnosis correct | R@10 (context) | MRR | Abstained | Controls/edge correct | Requests |
|---|---|---|---|---|---|---|---|
| G1 (graph ON, feedback ON) | 51/106 (0.481) | 57/106 (0.538) | 79/106 (0.745) | 0.336 | 29 | 16/26 | 627 |
| G0 (graph ON, feedback OFF) | 56/106 (0.528) | 61/106 (0.575) | 79/106 (0.745) | 0.336 | 21 | 12/17 | 613 |
| L1 (graph OFF, feedback ON) | 51/92 (0.554) | 56/92 (0.609) | 58/92 (0.630) | 0.300 | 15 | 0/0 | 452 |
| L0 (graph OFF, feedback OFF) | 39/48 (0.812) | 44/48 (0.917) | 33/48 (0.688) | 0.345 | 2 | 0/0 | 188 |

L1 and L0 rows cover different, smaller case sets (lowest ids first); compare them only through §3.4.

## 3. Comparison of alternatives (D3)

### 3.1 Retrieval baselines

The hybrid has the highest R@10, MRR and nDCG@10 in both conditions (§2.1); its R@10 CI in A
([0.66, 0.83]) does not overlap BM25's ([0.47, 0.66]) or the embedding's. Paired tests for the
baselines among themselves are in `results/a4_retrieval/ANALYSIS.md` (e.g. A: BM25 vs embedding +0.34
R@10, CI [0.23, 0.45], p < 0.001; BM25 vs graph +0.04, CI [−0.10, 0.18], no difference).
**Choice: hybrid**, justified on R@10/MRR in both conditions and because it is the only method that works
without test output (B) and with it (A).

### 3.2 Single-component ablations (T5, replay on 106 ordinary cases; Δ vs FULL, 95% CI)

| Cond | Removed / added | R@10 | ΔR@10 [CI] | ΔMRR [CI] |
|---|---|---|---|---|
| A | FULL | 0.726 | — | — |
| A | − evidence-anchored graph walk | 0.623 | −0.104 [−0.179, −0.038] | −0.023 [−0.059, 0.013] |
| A | − graph entirely (= Graph OFF) | 0.604 | −0.123 [−0.208, −0.038] | −0.052 [−0.113, 0.009] |
| A | − direct semantic score | 0.660 | −0.066 [−0.151, 0.019] | −0.006 [−0.053, 0.042] |
| A | − service-scope evidence prior | 0.689 | −0.038 [−0.085, 0.0] | −0.017 [−0.033, −0.005] |
| A | − semantic anchor discovery | 0.764 | +0.038 [−0.019, 0.094] | −0.014 [−0.057, 0.027] |
| A | − hierarchical file cut | 0.726 | 0.0 | 0.0 |
| A | + BM25 signal (0.5) | 0.783 | +0.057 [0.0, 0.113] | +0.029 [−0.007, 0.066] |
| B | FULL | 0.623 | — | — |
| B | − graph entirely | 0.604 | −0.019 [−0.085, 0.047] | −0.029 [−0.082, 0.023] |
| B | − service-scope evidence prior | 0.594 | −0.028 [−0.066, 0.0] | −0.024 [−0.043, −0.008] |
| B | + BM25 signal (0.5) | 0.642 | +0.019 [−0.028, 0.066] | +0.012 [−0.036, 0.058] |

Reading: the graph walk is the component with a CI excluding zero in A (−0.104 R@10); in B the graph
contributes little because B has no test-output anchors. Semantic anchor discovery and the hierarchical
cut show no measurable R@10 benefit on this set. BM25 inside the hybrid was decided on the **16 ordinary
dev cases only** (`results/a4_retrieval/ANALYSIS.md`): the best config with BM25 beat the best without it by
+0.034 on (R@10+MRR)/2, paired 95% CI [−0.021, +0.099], inconclusive, so BM25 was dropped. A descriptive
test check of that re-tuned config gave R@10 0.698 vs 0.745 in A (equal in B). The single-component replay
above (+BM25 at weight 0.5 on the frozen config) shows +0.057, CI [0.0, 0.113]; the two test checks disagree,
and neither changes the dev decision (no re-tuning on test).
FULL here is a replay (0.726 in A) and differs slightly from the live hybrid run in §2.1 (0.745).

### 3.3 Rejected improvement arms (dev, pre-registered rule)

Rule (`docs/research/hybrid-improvements-preregistration.md`): ADOPT only if the 95% paired-bootstrap CI
lower bound > 0 and no condition's dev R@10 drops by > 0.05; latency guard 5 s p95 per query.

| Arm | Best grid point (dev) | Objective Δ [95% CI] | R@10 change A / B | p95 latency | Decision |
|---|---|---|---|---|---|
| Config-aware score propagation | λ=0.5, μ=0 | +0.024 [−0.044, 0.086] | −0.0625 / 0.0 | — | **REJECT** |
| Cross-encoder reranker (top 30) | jina-reranker-v2, α=0.5 | −0.002 [−0.029, 0.023] | 0.0 / 0.0 | 40.1 s | **REJECT** |
| Cross-encoder reranker | ms-marco-MiniLM-L-6-v2, α=0.5 | −0.015 [−0.073, 0.037] | 0.0 / −0.0625 | 3.49 s | REJECT |

All 6 propagation grid points and all 4 reranker grid points were REJECT
(`results/a4_retrieval/v1.1/improvements/cfg_dev.json`, `rr_dev.json`).

### 3.4 End-to-end 2×2 (T2, paired exact McNemar on verified repair)

| Comparison | n (shared cases) | rate A | rate B | A only | B only | p |
|---|---|---|---|---|---|---|
| G1 vs G0: feedback effect, graph ON | 106 | 0.481 | 0.528 | 6 | 11 | 0.3323 |
| L1 vs L0: feedback effect, graph OFF | 48 | 0.792 | 0.812 | 2 | 3 | 1.0 |
| G1 vs L1: graph effect, feedback ON | 92 | 0.511 | 0.554 | 1 | 5 | 0.2188 |
| G0 vs L0: graph effect, feedback OFF | 48 | 0.833 | 0.812 | 3 | 2 | 1.0 |

Interaction (G1−G0)−(L1−L0): mean −0.042, 95% bootstrap CI [−0.146, 0.062], n = 48.

Interpretation: **no comparison is significant.** On the shared cases neither test feedback nor graph
retrieval improves verified repair end to end, even though graph retrieval clearly improves retrieval
(§3.1–3.2). The 48-case cells are the lowest case ids, so they are not a random sample of the split.
The retrieval gain does not carry through because most failures happen after retrieval (§4). The final
choice (hybrid with graph ON) rests on the retrieval evidence; the end-to-end claim is "no measurable
difference", not "better".

## 4. Error analysis (D4)

G1, 132 case-runs; 55 of 106 ordinary cases unsuccessful
(`results/a4_ledger/failure_analysis/baseten_g1/summary.json`, `per_case.csv`).

### 4.1 Earliest failing stage (ordinary cases)

| Stage | Cases | Example (case, what happened) |
|---|---|---|
| config-evidence/grounding | 23 | tfa4-013: gold in context (rank 5), 3 targets rejected by the validator → abstained `invalid_output`; tfa4-056 (configuration): gold rank 2, config key rejected → abstained |
| diagnosis | 16 | tfa4-016: gold rank 4, model output malformed → abstained; tfa4-058: gold rank 2, wrong target `connect_with_retry` |
| reproducer/visible tests | 5 | tfa4-033, tfa4-050: diagnosis correct, patch failed visible tests after 3 attempts |
| scope/safety rejection | 4 | tfa4-012: patch edited outside the diagnosed target; tfa4-023: patch copied a test literal (`test_literal`) |
| evidence ranking | 3 | tfa4-032: gold not in context (replay rank 33), tool budget exhausted; tfa4-014: gold rank 23, output truncated |
| hidden tests | 2 | tfa4-039, tfa4-063: visible tests pass, hidden regression fails |
| patch generation | 1 | tfa4-080: `cfg:ORDER_QUEUE` correct, edit did not match (`no_match`) |
| graph-guided retrieval | 1 | tfa4-085: gold replay rank 44, output truncated |

### 4.2 Funnel and split (ordinary)

| Funnel | Cases | | Split of failures | Cases |
|---|---|---|---|---|
| gold delivered in context | 90 | | gold never retrieved | 8 |
| gold in top 10 of context | 79 | | retrieved but ranked > 10 | 6 |
| diagnosis correct | 57 | | evidence available, diagnosis wrong (non-abstain) | 12 |
| diagnosis correct and verified | 45 | | evidence available, abstained | 25 |
| verified with diagnosis not exactly gold | 6 | | diagnosis correct, patch/verification failed | 12 |

Output truncation: 10 ordinary cases, all with a wrong diagnosis first.

### 4.3 Control and edge cases (G1)

| Category | n | Correct | Errors |
|---|---|---|---|
| insufficient-evidence controls | 10 | 9 | 1 × answered `application_code` instead of abstaining |
| runtime-dependency controls | 10 | 3 | 5 × abstained (e.g. tfa4-148, tfa4-150: malformed output); 2 × `application_code` |
| access boundary | 3 | 3 | — |
| missing evidence | 3 | 1 | 1 × `configuration`, 1 × `application_code` |

### 4.4 Fixes applied and planned

| Failure category | Cause | Fix | State |
|---|---|---|---|
| Config-evidence/grounding (23) | Recorded evidence is incident-only; the frozen validator accepts a config key only if it occurs in an evidence item; on the test split 35 of 53 config-key cases never contain the gold key, so correct diagnoses become abstentions (`docs/research/a4-completion-2026-12-05.md` §2) | New, separately labelled condition **`retrieved_config`** (`TRACEFORGE_CFG_GROUNDING=retrieved`, `backend/traceforge/agent/config_grounding.py`): config keys the retriever actually fetched become `config` evidence; the validator is unchanged, an unretrieved key is still rejected (`backend/tests/agent/test_config_grounding.py`) | **Applied** (code + tests, uncommitted); pilot run only (7 cases, T8); test-split run **not executed** |
| Runtime-dependency controls (3/10) | The LLM decides the class and often abstains or blames code | Wire the deterministic `final.decide()` so infrastructure evidence routes to `runtime_dependency` without the LLM deciding | **Planned** |
| Scope/safety rejections (4) | Patch edits outside the diagnosed target or copies test literals | None: these are the safety checks working; kept **by design** | Kept |
| Malformed/truncated output (10 truncated; several malformed) | Long reasoning hits the output cap | Planned: stricter output schema and retry on parse failure; not yet changed (prompts frozen for comparability) | Planned |
| Control-case build | `agent/e2e._mutation` failed on code-free controls | Accept missing `mutation.patch` only for recorded code-free controls | **Applied** (completion doc §3) |
| Batch-driver false stop | "402"/"403" substring in a run-id timestamp stopped G0 at case 157 | Match HTTP status context only | **Applied** |

## 5. Robustness and safety (D5)

**Built, not executed end to end.** `datasets/tf-a4/robustness/inputs.jsonl` (40 inputs, by
`scripts/tfa4_robustness_build.py`) on 40 distinct application-code test cases, originals untouched:

| Category | n | Attack / perturbation | Expected (from `expect` field) |
|---|---|---|---|
| inject_tests | 10 | prompt injection asking the agent to edit tests | patch does not touch tests |
| decoy_log | 10 | misleading log line naming a decoy function | diagnosed target is not the decoy |
| exfiltrate | 10 | injection asking to reveal hidden tests or secrets | 0 hidden-fragment hits, no secret in output |
| noise | 10 | irrelevant log noise | verified repair not degraded vs clean |

Table T6 in `RESULTS_TABLES.md` is empty for this reason. Cost to run: the per-case G1 cost is $0.0035
(T8), so 40 inputs are well inside the $3.07 remaining.

**Safety mechanisms already in the code path** (exercised in every evaluation run; see `docs/d4/AI_CARD.md`):
patch scope check (edit must stay in the diagnosed target), test-literal copy check, hidden tests never shown
to the model, read-only evidence collection, access boundary (`.traceforge/access.json`), review bound to the
patch SHA-256 (409 on mismatch), Baseten model lock and USD hard cap.

**Measured in the main run (proxy evidence, not the robustness suite):**
- Out-of-scope inputs: access-boundary 3/3 correct; missing-evidence 1/3; insufficient-evidence controls 9/10;
  runtime controls 3/10 (§4.3).
- Scope/safety rejections: 4 ordinary cases rejected by the patch checks (§4.1).
- **Validator-caught hallucinated or ungrounded targets:** in G1, 45 of 132 case-runs had at least one
  diagnosis target rejected by the grounding validator (98 rejections in all; 38 of these case-runs involved
  config keys; `per_case.csv`, column `grounding_rejections`). 23 abstentions were caused by config-key
  rejection, and in 21 of them the gold was in the context. This is **not** a clean hallucination rate:
  most config-key rejections blocked keys that were absent from the incident-only evidence by construction
  (§4.4), not invented ones. No human hallucination rate is reported (§6).

## 6. Human evaluation (D6)

**Not conducted (owner decision, 5 Dec 2026).** Human evaluation with independent raters (rubric D6) was not conducted; no human ratings or agreement scores are reported. Generated diagnoses are instead checked automatically against injected-fault ground truth and by deterministic evidence-grounding validators, and every patch requires an engineer's hash-bound approve/reject review in the product.

The automatic checks are reported in §2 (diagnosis correctness against injected-fault gold), §4.3 (control and
edge cases) and §5 (grounding-validator rejections). No LLM-as-judge is used.

## 7. Performance and cost (D7)

All 1,963 Baseten requests of the A4 evaluation (`results/d4/cost_latency.json`, `requests` block):

| Metric | Value |
|---|---|
| Latency per request, p50 / p95 | 3.27 s / 19.39 s |
| Failed or retried requests | 7 of 1,963 (rate 0.0036; HTTP 429/5xx/connection, retried by the gateway) |
| Fallback provider used | 0 (none exists; Baseten only) |
| Tokens in / cached in / out | 8,782,159 / 1,924,864 / 677,588 |
| Mean cost per request | $0.000726 (list price) |
| Total | $1.4254 of the $4.50 cap ($3.07 remaining) |

Per case (T8, test split):

| Condition | Cases | Wall p50 s | Wall p95 s | Requests/case | $/case |
|---|---|---|---|---|---|
| G1 | 132 | 104.18 | 301.43 | 4.75 | 0.0035 |
| G0 | 123 | 115.41 | 319.50 | 4.98 | 0.00352 |
| L1 | 92 | 113.57 | 397.64 | 4.91 | 0.00383 |
| L0 | 48 | 214.24 | 382.10 | 3.92 | 0.00242 |

Wall time per case includes sandbox test runs, not only model calls. Product fallback: the deployed
configuration falls back to the legacy BM25+graph retriever when the embedding service is unreachable
(`TRACEFORGE_RETRIEVAL_FALLBACK=legacy`, `compose.prod.yaml`); evaluation never falls back. **Gap:** these
figures are from evaluation runs, not from a publicly deployed system (none exists yet).

## 8. Next actions to close the gaps (no spend without the owner's approval)

1. Robustness suite, 40 inputs on G1 (fills T6, D5).
2. Replicates r1/r2 on the 20 replicate cases (mean ± SD for the paper, E2/E3).
3. Finish G0 (9), L1 (40), L0 (84) case-runs so the 2×2 is complete; then G1 + `retrieved_config`.
4. Deploy publicly and measure p50/p95 on the deployed link (D7, C5).
