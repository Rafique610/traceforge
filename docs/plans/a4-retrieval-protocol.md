# A4 retrieval protocol: four methods, two evidence conditions

Status: active (owner decisions 4 Dec 2026). Source of truth for how every retrieval run is fed and
scored. ADR 0004 §4.1a records the decision; this page is the how-to.

## Methods and owners

| Method | Who runs it | Notes |
|---|---|---|
| BM25-only | Ruhan | independent baseline |
| Embedding-only | Ruhan | independent baseline; pin the model and digest in the run record |
| Graph-only | Ruhan | independent baseline (`retrieval/pure_graph.py`) |
| Final hybrid | Claude (5 Dec, on Ruhan's instruction; Rafique out of usage): `retrieval_next/final.py` | Semantic Anchor Discovery → Hierarchical → Graph-Guided → Evidence-Based Ranking → Diagnosis/Abstention |

The old 2×2 (L0/G0/L1/G1) is withdrawn (ADR 0004 §6). On 4–5 Dec Ruhan delegated the three
baseline runs to Claude (`scripts/tfa4_run_baselines.py`; results in `results/a4_retrieval/`).

## Inputs (identical for all four methods)

- **Queries:**
  - v1: `datasets/tf-a4/retrieval/queries_A.jsonl` and `queries_B.jsonl`;
  - v1.1: `datasets/tf-a4/retrieval/v1.1/queries_{A,B}.jsonl`.
  - Each row has `case_id`, `split`, `service`, `condition` and `query`. A method reads only `query`
    and `service`.
- **Condition A:** incident + logs + stack trace + the failing-test output captured once on the
  faulty tree (`symptoms/<id>.json`).
- **Condition B:** incident + logs only.
- **Code snapshot:** the pristine lab plus the case's `mutation.patch` (as `retrieval.e1` does).
- **v1.1 evidence-boundary cases:** then call `retrieval_bench.a4_gold.apply_evidence_access(case, tree)`.
  - **Withheld** cases lose the gold file.
  - **Restricted** cases lose it too, and the snapshot gets `.traceforge/access.json` listing the
    refused path.
  - Methods index the snapshot as it is; they never read around a refusal.
- **Corpus:** `retrieval.corpus.build_corpus`. TOML values are indexed inside their settings key's
  chunk (4 Dec fix).
- **Never given to a method:** gold, patches, hidden tests, reproducer source, case fields other
  than the query.

## Output format (one JSONL row per case, method and condition)

```json
{"case_id": "tfa4-001", "method": "bm25", "condition": "A", "ranked": ["sym:lab/...::fn", "cfg:KEY"], "scores": [3.2, 2.9]}
```

- Return k=10.
- `scores` may be null if the method breaks ties by a documented rule.
- Config ids may be `cfg:<service>.<KEY>`; the scorer reduces them to `cfg:<KEY>`.
- Put runs in `results/a4_retrieval/runs/<method>_<condition>.jsonl`, with a run record: commit,
  model/digest, start/end, machine.

## Scoring

```
cd backend
.venv/Scripts/python.exe ../scripts/tfa4_score.py --version v1 ../results/a4_retrieval/runs/*.jsonl
```

- **Gold:** `retrieval/gold.jsonl`, which maps each case to exact corpus ids (`a4_gold.resolve_gold`).
- **Recall@K, MRR and nDCG** use `ordinary_retrieval` cases only. Missing-evidence,
  access-boundary and control cases are counted, but never scored as retrievable.
- **Outputs:** mean with a 95% bootstrap CI; the same without the 14 dev-overlap cases; paired
  bootstrap and sign tests for every method pair within a condition, and for A vs B per method.
- **Abstention metrics** for evidence-boundary and control cases come from the agent and hybrid run:
  - abstention precision and recall;
  - unsupported-answer rate;
  - correct evidence or access request, i.e. it names the withheld path.

## For Rafique (coordination)

1. **Loader.** `retrieval_bench/dev_loader.py` builds a "v5" query that adds the visible-test
   symptom. That is fine as condition A only if it equals the frozen A text. For A4, read
   `queries_{A,B}.jsonl`, or call `a4_gold.condition_query(case, cond, symptom)`; please do not build
   queries another way.
2. **Hybrid integration.** Expose the hybrid as a function `(query, service, tree) -> ranked hit
   ids [+ scores]` and the abstain decision. Claude wires it to the files above and runs both
   conditions.
3. **BM25 inside the hybrid** (open decision). Claude runs the hybrid with and without its BM25
   component on the **20 dev cases only**, under both conditions. Comparisons:
   - Recall@10 and MRR, both overall and on cases tagged identifier_overlap or vocabulary_mismatch;
   - candidate redundancy (overlap of the BM25-contributed candidates with the others);
   - latency.

   Decision rule:
   - keep BM25 if it helps on dev with a non-overlapping paired CI, or helps exact-identifier cases
     without hurting others;
   - drop it if it shows no gain;
   - if the result is inconclusive, take the simpler architecture.

   The final test split is never used for this decision.
4. **`corpus.py`.** It received two small fixes on 4 Dec: TOML values, and `qualified_id` keeping the
   declaring service. Please pull before your next commit to it.
