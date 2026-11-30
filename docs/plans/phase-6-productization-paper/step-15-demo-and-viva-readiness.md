# P6-S15 — Demo and viva readiness

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 15 |
| Task ID | P6-S15 |
| Primary owner | Both |
| Supporting | — |
| Priority | Highest (absent member = zero; G = 11 marks) |
| Effort | 2 days (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
A rehearsed live demonstration from a clean clone and the public link, with at least two difficult or failure cases, every member presenting a part, and each member ready for individual questions on the whole system. Rubric: G1 (3), G2 (8 per member), stage C live checks (start from repo, show a pipeline run, re-run a metric), eligibility A3/A4.

## C. Prerequisites
- P6-S02/S08 public link, P6-S07 reproduce script, P6-S06 explainers, P6-S10 failure cases, slides from P6-S04.

## D. Technical background
- **Script (~10 min, split between members):** problem in one sentence; public link: bundled case → live diagnosis (P6-S08); local: real incident → evidence → retrieval → diagnosis → patch → sandbox verification → review approve/reject; failure case 1: `insufficient_evidence` abstention; failure case 2: `runtime_dependency` diagnosed with no patch, or an injected log instruction ignored; provider failure → replay fallback; `python scripts/reproduce.py --live-retrieval`; CI run on the latest commit; observability panel.
- **Fallbacks:** pre-recorded video of the full flow; replayed runs; warm the free host 10 minutes before the slot; one laptop with images pre-pulled.

## E. Implementation instructions
1. `docs/submission/demo-script.md` with timings and who presents what.
2. Clean-clone rehearsal on the laptop that will be used: clone, `.env` from `.env.example`, one-command start, run the script end to end; fix anything that breaks.
3. Record the backup video.
4. Mock viva: each member asks the other 15 questions from the rubric (architecture, AI components, evaluation, paper, own code); note weak answers and study them.
5. Fill the group self-evaluation column of the rubric form with evidence links.

## F. Checklist
- [ ] Demo script with timings
- [ ] Clean-clone rehearsal passed
- [ ] Two failure cases shown working
- [ ] Backup video
- [ ] Mock viva both ways
- [ ] Self-evaluation form filled

## G. Expected deliverables
New: demo script, backup video (outside git if large), filled self-evaluation.

## H. Testing and validation
- Full rehearsal timed within the slot with both members presenting.
- Rehearsal repeated after any fix.

## I. Dependencies and integration
- **Depends on:** P6-S02, P6-S04, P6-S06, P6-S07, P6-S08, P6-S10.
- **Feeds:** final demonstration.

## J. Definition of done
Two clean rehearsals pass; owner approved.
