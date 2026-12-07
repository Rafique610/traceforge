# Targeted test evidence (2026-12-05)

Scope: a small, high-confidence pass over code changed today. No model/API calls were made
(no `tfa4_batch.py`, no evaluation runner `--real`, no Baseten key in the environment). Nothing was
committed. Windows 11, Git Bash, `backend/.venv/Scripts/python.exe`, pytest run from `backend/` with
`-q -p no:cacheprovider`. Docker Desktop running.

## Commands and results

| # | Command (from `backend/` unless noted) | Result |
|---|---|---|
| 1 | `docker ps -a` (no `tf-sbx-*` leftovers; `traceforge-lab-*`, `traceforge-db-1` and other projects left alone) then `pytest tests/sandbox/test_docker.py` | 12 passed (the 6 earlier teardown errors are gone) |
| 2 | `pytest tests/agent/test_baseten.py tests/agent/test_config_grounding.py tests/retrieval_bench/test_hybrid_fallback.py tests/retrieval_bench/test_hybrid_integration.py tests/evaluation/test_final_mode.py` | 32 passed |
| 3a | `pytest tests/reviews/test_review.py` (hash-bound approval, 409 on stale hash) | 18 passed |
| 3b | `pytest tests/repair/test_loop.py tests/repair/test_policy.py tests/repair/test_v5_scope.py` (repair loop, scope policy) | 41 passed |
| 3c | `pytest tests/agent/test_real_sources.py tests/agent/test_v5_symptom_evidence.py tests/agent/test_pipeline.py` (HiddenLeakGuard, handoff validators) | 58 passed |
| 3d | `pytest tests/regression/test_integration_pipeline.py tests/regression/test_runner_feedback.py` (leak guard in the regression runner) | 19 passed |
| 3e | `pytest tests/evaluation/test_real_run.py` | 4 passed |
| 4 | `python -m ruff check` on the 13 listed files | 17 findings, fixed; now "All checks passed!" (`ruff format --check` also clean) |
| 4b | Re-test after the lint edits: `pytest tests/agent/test_baseten.py tests/agent/test_gateway.py` and `pytest tests/evaluation/test_real_run.py tests/evaluation/test_eval_runner.py tests/evaluation/test_final_mode.py` | 30 passed; 34 passed |
| 5 | `python -c "from traceforge.evaluation.fingerprint import code_fingerprint as c;print(c()['sha256'])"` | `ee3d8d873a6e939451650d031a919799138e621859f79bdd91994af3f6456b51`, matches RC1 (checked before and after the lint edits; none of the edited files is in the fingerprint set) |
| 6 | From the repo root: `backend/.venv/Scripts/python.exe scripts/reproduce_main_tables.py` | All 8 steps passed (exit 0, about 41 s) |

Note on step 3: if test files from different directories go into one pytest call, collection
fails because each test directory has its own `conftest.py` with the same module name (for example,
`tests/repair` and `tests/regression`). This comes from how the tests were invoked, not from
the code. Each directory group was run on its own.

Note on step 6: SHA-256 hashes of all 277 output files were recorded before the run. Afterwards
`score.json`, `score.md`, the revised comparison, the failure analysis, the component ablation,
`cost_latency.json` and `docs/d4/RESULTS_TABLES.md` were byte-identical. Only
`results/a4_ledger/ledger.{jsonl,csv}` changed (the stored ledger was older than the current run
records). Running `tfa4_a4_ledger.py build` a second time gave identical bytes, so the build is
deterministic.

## What was fixed

All of these were lint fixes only. Behaviour is unchanged, and no tests or validators were changed.
- `traceforge/agent/baseten.py`, `gateway.py`, `evaluation/runner.py`: E501 long lines were wrapped
  (comment, docstring, conditional expression, message string split into adjacent literals).
- `traceforge/evaluation/real_run.py`: E501. The two inline `__import__("traceforge.retrieval_next.live")`
  expressions now go through a small `_live_mode(fn)` helper. The import is still lazy and still
  happens only when retrieval is `hybrid`.
- `scripts/tfa4_component_ablation.py`: I001 (import block sorted) and B905 (`zip(..., strict=False)`).
- `scripts/tfa4_human_eval.py`: B007 (unused loop variable renamed to `_cid`) and B905. (Script removed on 5 Dec 2026; human evaluation was done later with new tooling, see `docs/d4/D6_REVIEW.md`.)
- `scripts/tfa4_revised_compare.py`: B905.

No failing tests had to be fixed. `reproduce_main_tables.py` needed no change.

## Not verified here

- The live provider path: real Baseten/AxForge calls, rate limits, budget ledger under real
  traffic. All provider tests use monkeypatched or fake clients.
- The public deployment (hosted backend/frontend, TLS, secrets in the deployed environment).
- Frontend end-to-end tests (browser flows). None were run.
- The rest of the backend suite. Only the files listed above were run. The earlier full run gave
  1247 passed, 23 skipped and 6 errors, and those errors are the Docker teardown cases now passing in step 1.

## 7 Dec 2026: public-site fix (RC2 results on the Results tab and home page)

The first RC2 deployment carried the new numbers in the API but showed them only in a card on the Comparisons tab; the default Results tab and the home KPI still showed the frozen RC1 table. A shared `FinalResults` component now sits at the top of the Results tab and the home page. Checks run on the final commit: frontend `lint` (0 errors), `tsc -b`, `vitest run` (115 passed, including a new test that the page shows 85/106 (80.2%) against 67/106 (63.2%), the three runs 10, 11, 10, the dev split 10/11 and the D6 trust kappa), `vite build`, `pytest backend/tests/incidents/test_insights.py` (4 passed). A follow-up the same day added the RC2 row, the RC2 paired comparisons and the dashboard bars (frontend 115 passed again; the dashboard test now expects six bars and the RC2 KPI). The live site was then read in a browser and compared with these numbers; see `docs/d4/DEPLOYMENT.md`.
