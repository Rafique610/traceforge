# P5-S18 — Pure Graph ranker and Semantic baseline (ADR 0004 WP7)

## A. Task identification
| Field | Value |
|---|---|
| Phase | 5 Research completion |
| Step | 18 |
| Task ID | P5-S18 |
| Primary owner | Muhammad Rafique (built by Claude at his instruction, 4 Dec 2026) |
| Supporting | — |
| Priority | High (retrieval experiment, ADR 0004 §4) |
| Effort | 0.5 day (ASSUMPTION) |
| Status | COMPLETED (approved for commit, 4 Dec 2026) |

## B. Objective
Provide the two missing method arms of the A4 retrieval experiment (ADR 0004 §4.1) and a scorer to the §4.3 rules, so BM25, Graph, Semantic and the final architecture can be compared on identical inputs.

## C. Prerequisites
- Benchmark harness `traceforge.retrieval_bench` (registry, RepoContext, corpus, graph).
- Existing arms: `RET-L` (BM25), `RET-G` (hybrid: BM25 + graph features), `RET-E` (dense, `retrieval_next`).

## D. Technical background
- **Graph (`RET-GRAPH`, new).** Anchors from the evidence only (trace frames, config keys, failing-test names, routes: `build_query` anchors + symptom anchors). Bounded best-first traversal, at most 3 hops, hub down-weighting, over call, config-binding, service and test edges. Score per node = sum over anchors of `strength / (1 + path cost)`, where path cost sums `1 / (edge weight x confidence)`. Ties: more anchors reaching the node first, then hit id. Must not use BM25 scores or lexical tokens. Test chunks are not returned (gold is never a test).
- **Semantic (`RET-SEM`).** Alias of the existing `RET-E` arm (local Ollama embedding model, digest resolved from `/api/tags` and recorded, function-level corpus chunks, exact cosine search). No BM25, no graph.
- **Hybrid** (`RET-G`) is reported only as "hybrid", never as Graph.
- **Scorer (`retrieval_bench.a4_score`).** Recall@1/5/10 strict (all gold) and any (one gold), MRR, nDCG@10, gold-file and gold-symbol accuracy@1, root-cause localization (all gold in top 10), evidence coverage (share of dependency-path nodes returned). Fewer than k results count as misses; tie groups (equal scores, when a method reports scores) are scored at their pessimistic rank.

## E. Implementation instructions
1. `backend/traceforge/retrieval/pure_graph.py`: the ranker (no import of `lexical`/BM25).
2. Register `RET-GRAPH` in `retrieval_bench/methods.py`; register `RET-SEM` beside `RET-E` in `retrieval_next/bench_plugin.py`.
3. `backend/traceforge/retrieval_bench/a4_score.py`: the §4.3 metrics.
4. Unit tests in `backend/tests/retrieval_bench/`.

## F. Checks
- Unit tests: traversal hop limit, anchor-only input (no BM25), deterministic tie-break, scorer metrics on hand-computed lists, pessimistic tie rank.
- Smoke run of `RET-GRAPH` on the dev split only.
- Claude validates the scorer on 10 hand-scored cases (WP7 acceptance), separately.

## G. Out of scope (stop line)
Running any method on the frozen TF-A4-v1 set (the retrieval research experiment, WP9) is not part of this step. It starts only after Ruhan approves the freeze (owner instruction, 4 Dec 2026).

## H. Results (4 Dec 2026)
- Unit tests: `tests/retrieval_bench/test_pure_graph_and_a4_score.py` (10); retrieval suites 86 passed; ruff clean.
- Dev-split smoke (A3 dev, 31 cases, k=10, not the frozen set): RET-L R@10 0.790 / MRR 0.306; RET-G (hybrid) 0.839 / 0.390; RET-GRAPH 0.532 / 0.151. Weights untuned.
- Design note: file-definition edges are not walked (they made every function in a file as close as a direct caller).
- Open: the RET-SEM model (`unclemusclez/jina-embeddings-v2-base-code`) is not pulled in local Ollama; the scorer is not yet called by the harness (WP9 runner); the 10-case hand-scored scorer check is not done.
