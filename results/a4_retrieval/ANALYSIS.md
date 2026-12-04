# A4 retrieval comparison: three baselines and the final hybrid

Run by Ruhan on 5 Dec 2026 (`scripts/tfa4_run_baselines.py`, run records in `v1/runs/`), scored
with `scripts/tfa4_score.py`.

- **Inputs:** queries from `datasets/tf-a4/retrieval/queries_{A,B}.jsonl`.
- **Population:** the 100 ordinary-retrieval fault cases. The 20 controls are counted but not scored.
- **Settings:** k=10; 95% bootstrap CIs (2000 resamples, seed 4009); paired bootstrap and exact sign
  test. The paired tests are listed in full in `v1/summary.json`.
- **Methods:**
  - **BM25-only:** plain BM25Okapi over corpus chunks.
  - **Embedding-only:** `RET-SEM`, jina-embeddings-v2-base-code via Ollama, exact cosine.
  - **Graph-only:** `RET-GRAPH`, anchors from the condition's evidence in structured form, bounded
    traversal, no BM25.

## Results (Recall@10 and MRR, mean [95% CI])

| Method | A: incident + logs + test output | B: incident + logs |
|---|---|---|
| BM25-only | R@10 0.550 [0.45, 0.65], MRR 0.171 | R@10 0.430 [0.34, 0.52], MRR 0.177 |
| Embedding-only | R@10 0.210 [0.13, 0.29], MRR 0.070 | R@10 0.480 [0.39, 0.58], MRR 0.188 |
| Graph-only | R@10 0.510 [0.42, 0.61], MRR 0.178 | R@10 0.000 (no anchors) |

The full table (R@1/5, strict R@10, nDCG@10, and the results without the 14 dev-overlap cases) is
in `v1/summary.md`.

## Paired comparisons, Recall@10 (difference, 95% CI, sign-test p)

| Comparison | Difference | 95% CI | p |
|---|---|---|---|
| A: BM25 vs graph | +0.04 | [−0.10, 0.18] | 0.68 (no difference) |
| A: BM25 vs embedding | +0.34 | [0.23, 0.45] | <0.001 |
| A: graph vs embedding | +0.30 | [0.16, 0.43] | <0.001 |
| B: embedding vs BM25 | +0.05 | [−0.05, 0.15] | 0.42 (no difference) |
| B: BM25 vs graph | +0.43 | — | <0.001 |
| B: embedding vs graph | +0.48 | — | <0.001 |
| BM25, A vs B | +0.12 | [0.01, 0.23] | 0.050 |
| Embedding, A vs B | −0.27 | [−0.37, −0.17] | <0.001 |
| Graph, A vs B | +0.51 | — | <0.001 |

## Findings

1. **No single method wins both conditions.**
   - With test output (A), BM25 and graph are statistically tied (about 0.5 R@10) and both beat
     embedding.
   - With only the incident and logs (B), embedding and BM25 are tied (about 0.45) and graph cannot
     run.
2. **Pure graph retrieval depends on structured anchors.** It needs failing tests, stack frames or
   config keys. Incident text alone gives it nothing to start from, so it scores 0 under B, as the
   incident-only bias audit predicted (no incident names a file or module). This is the case for a
   hybrid in which semantic anchor discovery seeds the graph.
3. **Test output hurts the embedding method (−0.27).** A long block of test text dilutes the query
   vector away from the incident's meaning, while BM25 gains from exact identifiers in that output.
   This argues for treating the condition A evidence per method (lexical anchors from tests,
   semantics from the incident) rather than one concatenated query.
4. **R@1 is low for every method (≤ 0.11).** The baselines locate the area but rarely rank the root
   cause first. Ranking is the hybrid's job.
5. **Dev overlap does not drive the results.** R@10 on the 86 cases without dev overlap moves by
   ≤ 0.04 for every method and condition.

## TF-A4-v1.1 (106 ordinary cases; 3 missing-evidence, 3 access-boundary and 20 controls counted, not scored)

| Method | A | B |
|---|---|---|
| BM25-only | R@10 0.566 [0.47, 0.66], MRR 0.175 | R@10 0.434 [0.34, 0.53], MRR 0.176 |
| Embedding-only | R@10 0.217 [0.14, 0.29], MRR 0.069 | R@10 0.472 [0.38, 0.57], MRR 0.184 |
| Graph-only | R@10 0.491 [0.40, 0.58], MRR 0.170 | R@10 0.000 |

Paired R@10: A BM25 vs graph +0.075 [−0.07, 0.22] p=0.36; A BM25 vs embedding +0.349 p<0.001;
A graph vs embedding +0.274 p<0.001; B BM25 vs embedding −0.038 [−0.13, 0.06] p=0.57;
BM25 A−B +0.132 [0.03, 0.24] p=0.024; embedding A−B −0.255 p<0.001; graph A−B +0.491 p<0.001.
The v1 findings all replicate on v1.1. Full tables: `v1.1/summary.md`.

## Final hybrid (led and built by Ruhan on 5 Dec 2026; Rafique's implementation was not delivered)

Architecture and rules: `backend/traceforge/retrieval_next/final.py` (docstring). Local only, no
LLM. Signals: `scripts/tfa4_hybrid_features.py`; dev tuning, BM25 ablation, runs and decisions:
`scripts/tfa4_hybrid_eval.py`. Frozen config: `v1.1/hybrid_config.json`.

- **Semantic Anchor Discovery:** the top 10 symbols by cosine to the incident + logs become anchors;
  evidence anchors (tests, routes, config, frames) are added when present.
- **Graph-Guided Retrieval:** walks of at most 2 hops from semantic anchors and 3 from evidence anchors.
- **Hierarchical:** files ranked by their best candidate and the top 10 kept, except candidates
  reached from evidence anchors; other services' code is penalised.
- **Ranking:** 0.5·cosine + 0.5·evidence-graph + 0.5·semantic-graph (max-normalised).
- **Tuning:** a fixed grid of 288 configs per arm, on the 16 ordinary dev cases only.

**BM25 inside the hybrid (dev only).** The best config with BM25 beat the best without it by +0.034
on (R@10+MRR)/2, paired 95% CI [−0.021, +0.099]. Inconclusive, so by the protocol rule BM25 is
**dropped** (simpler architecture). A descriptive check on test agrees: adding BM25 gives R@10
0.698 vs 0.745 in A and equal in B. The test split was not used for the decision.

### Four-way comparison, TF-A4-v1.1, 106 ordinary test cases

| Method | A: R@10 | A: MRR | A: R@1 | B: R@10 | B: MRR | B: R@1 |
|---|---|---|---|---|---|---|
| BM25-only | 0.566 | 0.175 | 0.038 | 0.434 | 0.176 | 0.104 |
| Embedding-only | 0.217 | 0.069 | 0.019 | 0.472 | 0.184 | 0.075 |
| Graph-only | 0.491 | 0.170 | 0.066 | 0.000 | 0.000 | 0.000 |
| **Final hybrid** | **0.745** [0.66, 0.83] | **0.329** | **0.189** | **0.632** [0.55, 0.72] | **0.309** | **0.189** |

Paired R@10, hybrid minus each baseline (95% CI, sign test):

| | A | B |
|---|---|---|
| vs BM25 | +0.179 [0.07, 0.29], p=0.005 | +0.198 [0.09, 0.30], p<0.001 |
| vs Embedding | +0.528 [0.43, 0.63], p<0.001 | +0.160 [0.09, 0.24], p<0.001 |
| vs Graph | +0.255 [0.14, 0.37], p<0.001 | +0.632 [0.54, 0.73], p<0.001 |

MRR gains are all significant (p≤0.0015). Hybrid A−B: +0.113 R@10 (p=0.008).
On v1's 100 ordinary cases (a subset of v1.1): R@10 0.750 (A) and 0.630 (B), MRR 0.339 and 0.319.

**Component ablation** (post hoc, on test, fixed config, descriptive only;
`v1.1/hybrid_component_ablation.json`). R@10 in A / B:

| Variant | A | B |
|---|---|---|
| Final | 0.745 | 0.632 |
| Graph OFF (cosine + hierarchy only) | 0.623 | 0.623 |
| No semantic anchors | 0.774 | 0.623 |
| No evidence-anchor graph | 0.632 | 0.632 |
| No direct cosine | 0.660 | 0.642 |

The graph is what lifts A over Graph OFF (+0.12). Semantic anchors are what give the graph
something to walk in B; this is where pure graph scored 0. In A, semantic anchors trade
R@10 (−0.03) for MRR and R@1 (+0.013, +0.038).

### Diagnosis / abstention (v1.1 test; `v1.1/hybrid_abstention.json`)

| Condition | Abstention precision | Abstention recall | Unsupported answers | Correct action | Access request names the path | False abstention on 106 fault cases |
|---|---|---|---|---|---|---|
| A | 1.00 | 0.88 | 0.12 | 0.88 | 3/3 | 0 |
| B | 0.76 | 0.50 | 0.50 | 0.50 | 3/3 | 4 |

- **Access boundary:** 3/3 request access to the exact refused path.
- **Runtime controls:** 10/10 reported as a runtime dependency in both conditions.
- **Insufficient-evidence controls:** 10/10 abstain in A, because no visible test fails. In B,
  with incident and logs only, they are indistinguishable from faults: 9 answered, 1 reported as
  a runtime dependency.
- **Missing evidence (gold file absent):** 0/3 detected in either condition. Nothing in the
  evidence reveals the absence; this is a known limitation.
- **Rule changes on dev:** the rules were revised twice, each time from a dev-case error.
  - dev-03: a recovered retry logged at INFO counted as an infrastructure failure. Infra
    signatures now count only on non-INFO lines.
  - dev-16: a reproducible in-process test failure in A now overrides the infra rule.
  - Disclosure: the first full run's test counts were printed before these dev-driven revisions.

## Status

| Experiment | Status |
|---|---|
| v1 baselines (3 methods × 2 conditions) | Completed |
| v1.1 baselines | Completed |
| Final hybrid (v1.1, both conditions, + v1 subset) | Completed |
| BM25-inside-hybrid ablation (dev only) | Completed: BM25 dropped |
| Diagnosis / abstention metrics | Completed (retrieval-level rules; no LLM diagnosis) |
