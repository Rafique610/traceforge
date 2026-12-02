# Phase 6 — Productization and paper (Assignment 4)

**Status:** IN PROGRESS (status sync 2026-11-25: P6-S02 partial, P6-S03 implemented and tested)

## Phase information
- **Purpose:** meet Assignment 4's engineering requirements (containerisation, CI/CD, public deployment, AI tool declaration) and produce the research paper and investor pitch.
- **Objectives:** a security test suite that fails if any guard is removed; CI on every PR; two-stage images; a public link for the reviewer app; a polished UI with an audit view and experiment comparison; the paper and pitch built from saved results.
- **Scope:** product hardening and written outputs. No new research experiments.
- **Expected outcome:** milestone **M6**: Assignment 4 submission.
- **Prerequisites:** M4; P5-S02 and P5-S03 results for the paper and comparison view.

## Task overview
| Step ID | Task | Responsible | Dependencies | Status |
|---|---|---|---|---|
| [P6-S01](step-01-security-hardening.md) | Security hardening (TRAC-26) | Rafique | P4-S03 | NOT STARTED |
| [P6-S02](step-02-ci-and-deployment.md) | CI, images, public deployment (TRAC-30) | Taha (deployment), Rafique (CI) | P4-S03 | PARTIALLY COMPLETE (no GitHub run, no host) |
| [P6-S03](step-03-ui-polish-and-audit-view.md) | UI polish + audit view (TRAC-31) | Taha (any further change); Ruhan approves | P4-S03, P5-S02 | IMPLEMENTED, TESTED; NOT REVIEWED/APPROVED |
| [P6-S04](step-04-paper-and-pitch.md) | Paper, documentation, investor pitch (TRAC-32) | Taha (lead), Rafique; Claude (evaluation sections) | P5-S02, P5-S03 | NOT STARTED |
| [P6-S05](step-05-claims-table-and-scope-lock.md) | A4 claims table and scope lock | Rafique (+Ruhan) | — | NEEDS REVIEW |
| [P6-S06](step-06-owner-sign-off-of-assisted-code.md) | Owner sign-off of assisted code | Both | P6-S05 | NOT STARTED |
| [P6-S07](step-07-reproduce-main-results-table.md) | Reproduce main results table (live re-run metric) | Rafique (Claude verifies from a clean clone) | P6-S05, P5-S06, P5-S02 | NOT STARTED |
| [P6-S08](step-08-hosted-diagnosis-path.md) | Hosted diagnosis path on the public deployment | Taha | P6-S02, P1-S05 | NOT STARTED |
| [P6-S09](step-09-ai-observability-and-cost.md) | AI observability, performance and cost | Rafique (implementation), Claude (measurement) | P1-S05 | NOT STARTED |
| [P6-S10](step-10-robustness-and-hallucination-evaluation.md) | Robustness, safety and hallucination evaluation | Claude | P6-S05, P6-S09 | NOT STARTED |
| [P6-S11](step-11-human-evaluation.md) | Human evaluation with external raters | Claude (+Rafique, Taha: raters) | P6-S05 | NOT STARTED |
| [P6-S12](step-12-a4-error-analysis.md) | A4 error analysis | Claude | P5-S03, P6-S10, P6-S11 | NOT STARTED |
| [P6-S13](step-13-a3-feedback-ai-card-and-declaration.md) | A3 feedback response, AI card, AI tool declaration | Taha | owner, P6-S05, S09–S11 | BLOCKED (A3 feedback text needed) |
| [P6-S14](step-14-branch-and-pull-request-workflow.md) | Branch and pull request workflow | Rafique | owner decision | BLOCKED (conflicts with no-PR rule) |
| [P6-S15](step-15-demo-and-viva-readiness.md) | Demo and viva readiness | Both | P6-S02, S04, S06–S08, S10 | NOT STARTED |

**A4 owners (2 Dec 2026):** the Responsible column follows ADR 0004 §7. Rafique and Taha implement; Claude reviews the cases and runs every evaluation; Ruhan oversees, signs off and submits, with no implementation or case-by-case review.

P6-S05 to P6-S15 were added on 30 Nov 2026 from the A4 council plan (`docs/research/a4-council-plan.md`). The council also recommends cutting P5-S09, P5-S11, P5-S13, P5-S14 and extra model-sensitivity runs; that is applied in P6-S05 after owner approval, not before.

## A4 order (from the council plan)
- **Week 1, gates:** P6-S05 first, then in parallel: P6-S14 (decision), P6-S02 host + P6-S08 (Taha), P6-S07 (Rafique), P6-S06 (both), start recruiting raters for P6-S11, P6-S09.
- **Week 2, evaluation:** P5-S03 on the locked subset, P5-S02, P6-S10, P6-S01, P6-S11.
- **Week 3, written work and demo:** P6-S12, P6-S13, P6-S04, P6-S03 (only if time), P6-S15.

## Execution order (original)
- P6-S01 and P6-S02 can start right after A3 delivery, in parallel with Phase 5 runs (which are mostly unattended wall-clock time).
- P6-S02 should land early: once CI is a required check on `main`, every later PR benefits.
- P6-S03's comparison view needs P5-S02 output; the audit view does not.
- P6-S04 last; drafting of sections not depending on final numbers (intro, related work, system description) can start any time.

## Deliverables
`tests/security/` suite; `.github/workflows/ci.yml`; two-stage Dockerfiles for backend and frontend; public deployment + ADR; polished UI; paper PDF, documentation, pitch deck.

## Completion criteria
- [ ] Security suite in `task test`; each test fails when its guard is removed
- [ ] CI required on `main` and green
- [ ] Public link works and shows saved runs/reports
- [ ] Audit and comparison views with screenshots
- [ ] Paper reviewed by both; every number traceable to saved runs; references re-verified
- [ ] Pitch deck from the Lean Canvas

## Handoff
Final submission; tag `a4-submission` after explicit approval.

## Navigation
- [P6-S01 Security hardening](step-01-security-hardening.md)
- [P6-S02 CI and deployment](step-02-ci-and-deployment.md)
- [P6-S03 UI polish and audit view](step-03-ui-polish-and-audit-view.md)
- [P6-S04 Paper and pitch](step-04-paper-and-pitch.md)
- Previous: [Phase 5](../phase-5-research-completion/README.md) · [Plans README](../README.md)
