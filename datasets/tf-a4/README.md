# TF-A4: how to add a case (builders)

Design and rules: [ADR 0004](../../docs/adrs/0004-a4-evaluation-design.md) §3.

## Files of one case (`<id>` = for example `tfa4-001`, dev set `tfa4-dev-01`)

| Path | Content | Model sees it |
|---|---|---|
| `datasets/cases/<id>/case.json` | the record (schema: `backend/traceforge/contracts/schema/tfa4_case.json`, samples: `contracts/samples/tfa4_case.*.json`) | only `incident_text`, `logs`, `stack_trace`, `reproduction_steps` |
| `datasets/cases/<id>/mutation.patch` | clean lab -> faulty lab (`git diff` of `lab/` works); the gold patch is its reverse. Edits existing files only. None for controls | no |
| `datasets/cases/<id>/meta.json` | optional: `runtime.stop`, `allowed_terms`, `allowed_shared` (each with a reason) | no |
| `datasets/reproducers/<id>/test_*.py` | the failing reproducer | yes |
| `datasets/hidden_tests/<id>/test_*.py` | hidden regression tests (required for known-fault cases) | never |

`split` is `dev` for TF-A4-dev and `test` for final candidates. Do not edit the lab itself:
put the fault only in `mutation.patch`.

## Steps

1. Write the files. In `case.json`, `base_sha`, `visible_test_ids`, `hidden_test_ids` and the
   gold symbol line numbers may be placeholders (`""`, `[]`, `1`).
2. `task case:verify CASE=<id> -- --fill --static` writes those fields and runs the static checks.
3. `task case:verify CASE=<id>` runs the real sandbox (Docker Desktop on). Exit 0 PASS, 1 FAIL,
   2 BLOCKED. Read the `leak_review` line: those mentions do not fail but must make sense.
4. `task case:coverage` shows rule problems and remaining quota shortfalls.
   `task case:coverage -- --write` saves `design_matrix.csv` and
   `datasets/manifests/tf-a4-candidates.json` / `tf-a4-dev.json`. These are generated: after a
   merge conflict, regenerate them, never hand-merge. `tf-a4-v1.json` is made only at the freeze.

`similar_symptom_pair` cases share a `pair_id`. `multiple_faults` cases list every fault, with
exactly one `primary` (the one the reproducer exposes).

## New lab service

The third service is `lab/billing` (usage metering and invoicing; contract in
`lab/billing/CONTRACT.md`). `task lab:suite SERVICE=billing` runs its clean suite 3x. A case's
snapshot holds the shared lab files, `shop_api`, `worker` and its own service only, so billing
files are absent from `shop_api` and `worker` cases.

Any `lab/<name>/` with a `tests/` folder is picked up by the validator with the lab's usual
requirements (`LAB_REQS` in `faultgen/validate.py`; add a package there if the service needs one).
Adding it does not change the `base_sha` of `shop_api` or `worker` cases, **provided the existing
shared files in `lab/` (`compose.yaml`, `conftest.py`, `pytest.ini`) are not edited**; keep the
service's own Compose file inside `lab/<name>/`.

## Dev set (TF-A4-dev)

`tfa4-dev-01` to `-20`: 8 code, 6 configuration, 2 interacting, 2 outage controls, 2
insufficient-evidence controls (`shop_api` 5, `worker` 6, `billing` 9). Used for tuning and the
pilot only, never reported. Their mechanisms must not be reused in the final set. Logs are lines
captured from a run of each reproducer in the sandbox image, with lines naming the cause removed.

## Worker reproducers

The sandbox puts `lab/worker` on the import path, so `lab/worker/queue.py` hides Python's `queue`
module. A worker reproducer that imports the real `redis` package fails to load: replace
`sys.modules["redis"]` with a stand-in, as the dev cases do.

## Not covered by these tools

Retrieval-bias scores and labels, and the accept/reject decision, belong to the independent
review (`review_log.csv`, ADR 0004 §3.7).
