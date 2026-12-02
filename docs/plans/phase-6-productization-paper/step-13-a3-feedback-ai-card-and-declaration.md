# P6-S13 — A3 feedback response, AI card and AI tool declaration

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 13 |
| Task ID | P6-S13 |
| Primary owner | Taha Ahmed (reassigned 2 Dec 2026, ADR 0004 §7) |
| Supporting | Muhammad Rafique; Claude supplies the evaluation facts. The declaration states that Claude reviewed the cases and ran the evaluation |
| Priority | High (cheap marks, deductions avoided) |
| Effort | 1.5 days (ASSUMPTION) |
| Status | BLOCKED (A3 feedback text not in the repo; ask the owner) |

## B. Objective
Three short submission documents: how Assignment 3 feedback and scope changes were handled, the AI card, and the AI tool declaration. Rubric: B3 (3), F3 (2), deduction for a missing declaration (-3). P6-S04 keeps the README, architecture document, paper and pitch; its "AI-tool declaration" item is delivered here.

## C. Prerequisites
- The A3 feedback received (from the owner). Supervisor's written agreement to scope changes, if any (see P0-S04 open item).
- P6-S05 claims, P6-S09/S10/S11 results for the AI card numbers.

## D. Technical background
- **Feedback response:** table of each feedback point → what changed → evidence (commit, file, result) → status. Scope changes since the proposal (e.g. dense retrieval NO-GO, reduced RC1 evaluation, local model for A4 runs) each with the evidence that justified it and supervisor agreement.
- **AI card, per component (retrieval, diagnosis, repair):** models and versions (exact ids), purpose, data, evaluation results (from the claims table), known limitations, risks, safeguards. Retrieval is stated as deterministic.
- **AI tool declaration:** which AI tools were used (coding assistants, writing tools), for what, by whom, and how outputs were checked. Must include the Claude-assisted implementation sessions recorded in `TEAM_WORK_DISTRIBUTION.md` section 7.

## E. Implementation instructions
1. `docs/submission/a3-feedback-response.md`.
2. `docs/submission/ai-card.md`.
3. `docs/submission/ai-tool-declaration.md`.
4. Link all three from README.

## F. Checklist
- [ ] A3 feedback obtained
- [ ] Feedback response table
- [ ] Scope changes with evidence and supervisor agreement
- [ ] AI card for 3 components
- [ ] AI tool declaration
- [ ] Linked from README

## G. Expected deliverables
New: three files in `docs/submission/`. Modified: README.

## H. Testing and validation
- Every number in the AI card matches a row of `docs/research/a4-claims.md`.
- Every model id matches the gateway config used in the runs.

## I. Dependencies and integration
- **Depends on:** owner (feedback text), P6-S05, P6-S09, P6-S10, P6-S11.
- **Feeds:** submission package, P6-S04.

## J. Definition of done
Three documents complete and linked; owner approved.
