# ADR 0006: Attempt recovery, layered hierarchy and reinvestigation

**Status:** ACCEPTED as opt-in / additive (6 Dec 2026, owner direction "Repair Accuracy, Interactive Graph & Product Refinement"). Defaults are unchanged.
**Code:** `backend/traceforge/agent/attempt_recovery.py`, `backend/traceforge/executions.py`, `backend/traceforge/codeintel/hierarchy.py`, `frontend/src/hierarchy/`, `frontend/src/incidents/ExecutionPanel.tsx`.
**Does not change:** the RC1 fingerprint (the recovery wraps `repair_run.ask_patch` and `repair_run.run_repair` from outside), patch limits (2 files, 60 changed lines), test protection, hidden-test isolation, sandbox verification, the hash-bound review, the frozen cases, labels and scoring.

## 1. Attempt recovery (accuracy)

**Measured gap** (saved TF-A4 test records, best condition): 23 of 40 unverified ordinary cases ended in an attempt-level rejection, not in a wrong fix. `output_truncated` (9): the model spent the 8,192-token output budget thinking, and an empty reply ends the case at once. `no_match` / `ambiguous_match` (4), `test_literal` (6), `edit_outside_diagnosed_target` (4): rejected before any test ran, and the next attempt received no feedback.

**Decision** (`TRACEFORGE_ATTEMPT_RECOVERY=on`, batch flag `--attempt-recovery`, ledger label `_recov`):

1. After a truncated reply with no content, ask once more with a short instruction and an output budget of 12,288 tokens (one extra request at most per attempt).
2. When the previous edit was rejected by the deterministic checks, re-derive the reason from the repository at the base revision (never from tests, hidden suites or labels) and give it to the next attempt: the nearest real lines for a SEARCH text that does not match, the number of places an ambiguous one matches, or the policy or scope reason.

No limit changes. With permissions active the scope check is not re-run (it could raise a second request). **Measured (6 Dec 2026, one run, frozen 106-case split, on top of G1 + retrieved config + declared scope):** 67/106 verified (63.2%) against the previous best 66/106, +1 case, +0.9 percentage points, exact McNemar 7 gained / 6 lost, p = 1.0, so no effect is demonstrated. The 85/106 target was **not reached**. Rejection feedback preceded a verified repair in 4 cases that had not verified before; the truncation retry reached 9 ordinary cases and converted none; 6 previously verified cases were lost without any recovery event, which shows the run-to-run variation that bounds what a single run can say. Cost of the run: 590 requests, $0.5454. All generated patches (92) stayed within the limits; controls 16/26 (previous 14/26). Details: `docs/d4/EVALUATION_REPORT.md` §2.3.

## 2. Layered hierarchy (product)

`build_hierarchy(graph)` maps the real code graph to seven layers: Repository, Service, Package, File, Class, Function, Variable / configuration key. Test code is left out and counted. The snapshot (`/insights/hierarchy`) carries only graph facts: names, paths, line ranges, parents and the typed links. The 3D canvas and the 2D layer view read the same index and the same layout, so selection, collapsed branches and camera are shared. A dependency-free canvas projection is used (no 3D library). With `?incident=` the saved report, events and permission requests are drawn on top; nothing is recomputed and no model is called.

## 3. Reinvestigation (history)

The state machine starts only from `CREATED` and its audit trail is insert-only, so an old investigation is never rewritten. **Reinvestigate creates a new incident** with a `reinvestigation_of` event, and runs it in a fresh disposable copy `<scratch>/repos/inv-<id>` built from the dataset case (the dataset, lab sources, hidden tests and gold files are only read). Executions keep their copy; it can be browsed (`safe_join`: no absolute paths, `..`, symlinks or junctions; resolved path inside the copy) and deleted (only that directory, never while running). Browsing and reopening never call the model; only `POST /incidents/{id}/reinvestigate` does, after a confirmation in the UI. The public showcase stays read-only.
