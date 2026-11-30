# P6-S06 — Owner sign-off of assisted code

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 6 |
| Task ID | P6-S06 |
| Primary owner | Both (each in their own track) |
| Supporting | — |
| Priority | Highest (viva risk) |
| Effort | 2 days each (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
Every piece of code the A4 submission relies on is understood, re-run and signed off by the member who owns that folder. Code that will not be defended in the viva is removed or marked out of scope. Rubric: G2 individual viva (8 per member), "low individual contribution" and "unverifiable results" deductions.

## C. Prerequisites
- P6-S05 claims table (tells you which code the claims depend on).

## D. Technical background
- Much of Track A (lab, sandbox, evidence, codeintel, retrieval, metrics, P5 studies) and Track B was implemented by a Claude-assisted session and is not reviewed (`TEAM_WORK_DISTRIBUTION.md` section 7, `RUHAN_TASK_TRACKER.md`, `RAFIQUE_HANDOFF.md`).
- The viva asks each member about the whole system and their own code; each member must also be able to explain the other's modules at a high level.

## E. Implementation instructions
1. List the modules each claim in `docs/research/a4-claims.md` depends on.
2. Rafique: review and re-run `lab/`, `datasets/`, `sandbox`, `evidence`, `codeintel`, `retrieval`, `evaluation/metrics`, P5-S06/S07/S08/S12/S15/S16 code. Ruhan: `incidents`, `agent`, `repair`, `reports`, `reviews`, `github`, `evaluation/runner`, `frontend`, P5-S10/S17.
3. For each module record in `docs/research/a4-signoff.md`: keep / simplify / remove, tests run and result, open questions.
4. Remove or move to an opt-in research folder anything marked remove; make sure tests still pass.
5. Each member writes a one-page explainer of their modules for the other (feeds P6-S15 mock viva).
6. Update the step Status lines and `RUHAN_TASK_TRACKER.md` for everything reviewed.

## F. Checklist
- [ ] Module list per claim
- [ ] Rafique's modules signed off
- [ ] Ruhan's modules signed off
- [ ] Removed code gone, tests green
- [ ] Two explainers written
- [ ] Trackers updated

## G. Expected deliverables
New: `docs/research/a4-signoff.md`, two explainers. Modified: trackers, step Status lines, possibly removed code.

## H. Testing and validation
- Full test suite green after removals (`task test`).
- Every "keep" module has at least one test the owner has run locally.

## I. Dependencies and integration
- **Depends on:** P6-S05.
- **Feeds:** P6-S15 (mock viva), P6-S04 (paper accuracy).

## J. Definition of done
Both sign-off tables complete, tests green, owner approved.
