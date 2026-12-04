# A4 retrieval comparison: independent baselines (TF-A4-v1)

Run by Claude on 5 Dec 2026 (`scripts/tfa4_run_baselines.py`, run records in `v1/runs/`), scored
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

## Status

| Experiment | Status |
|---|---|
| v1 baselines (3 methods × 2 conditions) | Completed |
| v1.1 baselines | Completed |
| Final hybrid | Blocked: Rafique's implementation has not been pushed |
| BM25-inside-hybrid ablation (dev only) | Blocked on the hybrid |
