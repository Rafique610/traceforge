# Reproducing the submitted results

Everything below reads saved run records and spends no model credit. Use the backend virtual environment (`cd backend && uv sync`) so the project imports resolve; commands are run from the repository root.

| What | Command | Reads | Writes / checks |
|---|---|---|---|
| Main A4 tables (frozen RC1 included) | `python scripts/reproduce_main_tables.py` | `results/final/tfa4`, `runs/baseten_usage.jsonl` (when present), committed ledgers | `results/a4_ledger/`, `results/d4/cost_latency.json`, tables in `docs/d4/RESULTS_TABLES.md` |
| RC2 report (full run, repeat runs, dev split) | `python scripts/tfa4_rc2_report.py` | `results/a4_ledger/ledger.jsonl` | `results/a4_ledger/revised/rc2_targeted.json` (`full_rc2`, `replicates_rc2`, `dev_split_rc2`). The earlier targeted-phase block also needs the regression-sample list (`phaseB.json`, via `TF_SCRATCH`), which is not in the repository; the committed JSON is its record |
| D6 round-2 agreement | `python scripts/tfa4_d6_agreement.py` | `results/d6/round2/rating_sheet_{Ruhan,Rafique}_filled.csv` | recomputes the point estimates and compares them with `agreement_ruhan_rafique.json` (prints `point estimates match` or the mismatch) |
| RC2 against every earlier condition | `python scripts/tfa4_rc2_compare.py` | `results/a4_ledger/ledger.jsonl` | `results/a4_ledger/revised/rc2_comparisons.json` (RC2 row and paired McNemar counts; descriptive only) |
| Website data snapshot | `python scripts/build_showcase_insights.py` | the files above | `backend/traceforge/showcase_data/insights/*.json` |

Headline numbers these files contain: frozen RC1 final run 67/106 ordinary cases verified (63.2%); opt-in RC2 run 85/106 (80.2%; Wilson 95% 71.6% to 86.7%); controls 16/26 in both; RC2 repeat runs on 20 stratified cases 10, 11, 10 of 13 ordinary verified; development split 10/11; D6 round 2 trust Cohen's kappa 0.73 and quadratic-weighted kappa 0.80 to 0.83 on 15 outputs. RC2 is one run per case, not a held-out estimate, and its nine fixes were not ablated individually.

Tests (no model calls):

```bash
task test                                   # backend: cd backend && uv run pytest
task lint                                   # ruff check and format check
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend lint
pnpm --dir frontend test -- --run           # 115 tests at the final commit
pnpm --dir frontend build
```

Re-running the model conditions needs a Baseten key in `.env` (`baseten_api`) and spends credit; see `docs/d4/DEPLOYMENT.md` and `scripts/tfa4_batch.py`. The D6 blinded packets and the case-id keys are not needed to reproduce any number above; the keys are deliberately not included in the submission.
