# Hybrid improvements: pre-registration (written 5 Dec 2026, before any run)

Basis: `docs/architecture/FINAL_ARCHITECTURE_RESEARCH.md` (approved by the owner on 5 Dec 2026). Priorities:

1. Integrate the evaluated hybrid into `investigate`, with the old L/G retrieval behind a fallback flag.
2. Config-aware score propagation (recommendation #2).
3. A local cross-encoder reranker on the top 30 (recommendation #8).

## Fixed baseline

- The evaluated hybrid: `retrieval_next/final.py`, `Config(w={cos:.5, gs:.5, ga:.5, bm25:0}, w_file=0, files=10, off_service=0.2)`.
- Results: `results/a4_retrieval/v1.1/runs/hybrid_{A,B}.jsonl`.
- None of this is modified. New arms are written to new files only:
  - `results/a4_retrieval/v1.1/improvements/`;
  - `hybrid_relations/` (cached chunk text and config relations).

## Data use

- **Selection** (any weight, model or α): the 16 ordinary TF-A4-dev cases × conditions A and B, from the cached signals. No test case is read for selection.
- **Test**: v1.1 test, 106 ordinary cases. Each frozen arm is run **once** after its dev decision, for reporting only. Nothing is re-tuned after a test result.

## Arms

| Arm | Change vs the baseline | Dev grid (fixed now) |
|---|---|---|
| CFG | After the stage score, each config key gets `s(key) += λ · max s(reader)` over the symbols that read it (reads_config / settings binding, from the graph). Each reader gets `s(reader) += μ · s(key)`. | λ ∈ {0.25, 0.5, 1.0}, μ ∈ {0, 0.25} |
| RR | The top 30 of the baseline are reordered by `α · norm(rerank) + (1−α) · norm(base)`. | model ∈ {jina-reranker-v2-base-multilingual, ms-marco-MiniLM-L-6-v2} (fastembed ONNX, CPU, local); α ∈ {0.5, 1.0} |
| CFG+RR | CFG first, then RR, each with its dev-chosen setting | none (no joint search) |

Reranker input:
- the query is the condition's query text, cut to 2,000 characters;
- the document is `"{kind} {name}\n{chunk text}"`, cut to 2,000 characters;
- the model's own maximum length applies.

## Metrics

- R@1, R@5, R@10, MRR and nDCG@10, with the existing scorer (`a4_score.score_case`).
- Latency per query: median and p95 of the added stage.
- Dev objective: `(R@10 + MRR) / 2`, pooled over A and B (as in the BM25 ablation).

## Decision rule per arm (applied mechanically on dev)

The difference is arm minus baseline on the per-case objective. Paired bootstrap: 2,000 resamples, seed 4009.

| Outcome | Condition |
|---|---|
| **ADOPT** | Lower bound of the 95% CI > 0, and no condition's mean dev R@10 drops by more than 0.05 |
| **PROVISIONAL** (owner decides; not integrated by default) | Mean ≥ +0.03, CI lower bound ≥ −0.02, no R@10 drop > 0.05 |
| **REJECT** | Anything else |

A latency guard also applies: if the added p95 latency is above 5 s per query on this machine, the outcome becomes **owner decision**, whatever the accuracy.

The combination CFG+RR is evaluated only if both arms are ADOPT. The same rule applies, against the best single arm.

## Test reporting

For every arm and condition, versus the baseline:
- paired 95% bootstrap CIs and the sign test;
- regressions, listed per case: a baseline hit at @10 that the arm loses.

Test results never change a decision; they are reported as they are.

## Integration and dev pilot

- **Flag:** `TRACEFORGE_RETRIEVAL=hybrid|legacy`. The default stays **legacy** until the owner approves switching it.
- **Configuration:** the integrated configuration is the baseline hybrid plus the ADOPTed arms only.
- **Pilot:** 6 TF-A4-dev cases, pipeline v5, one provider path, hybrid flag on.
- **Verified per case:**
  - (a) the run record shows retrieval mode `hybrid` and its ranked ids;
  - (b) the context bundle the model received contains those chunks;
  - (c) diagnosis completes;
  - (d) the sandbox repair loop runs (visible suite, then the hidden suite once);
  - (e) no hidden-test material appears in any prompt (the existing leak guard).

The pilot is a functional check, not an accuracy claim.
