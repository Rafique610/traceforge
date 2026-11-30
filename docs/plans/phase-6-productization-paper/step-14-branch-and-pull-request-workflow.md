# P6-S14 — Branch and pull request workflow for A4

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 14 |
| Task ID | P6-S14 |
| Primary owner | Muhammad Rafique (repository owner) |
| Supporting | Muhammad Ruhan Kamran |
| Priority | Highest (history cannot be fixed later) |
| Effort | 0.5 day (ASSUMPTION) |
| Status | BLOCKED (owner decision: conflicts with the current no-PR rule) |

## B. Objective
Make the remaining A4 history show branches and pull requests for major changes, with CI required before merge. Rubric: C1 (2): "branches and pull requests used for major changes".

## C. Prerequisites
- **Owner decision.** `AGENTS.md` and `docs/invariants/processes.md` currently say "No pull requests and no step branches; commit on main". The rubric asks for the opposite. The owner decides; if approved, the rule changes in `processes.md` (and the routing note in `AGENTS.md`), logged in `.memory/` with how to revert.

## D. Technical background
- Proposed rule: one branch and one PR per step (`<member>/P6-Sxx-short-name`); docs-only or one-line fixes may go straight to main. Merge after CI passes; review by the other member optional but encouraged (a review comment is good evidence for C1).
- Branch protection on `main`: require the CI checks (backend, contracts, frontend, docker, and P6-S07's reproduce job). Force push and deletion stay blocked.
- Every member must have commits and PRs (C1 says "from every member").

## E. Implementation instructions
1. Owner decision recorded.
2. Update `processes.md` (and `AGENTS.md` Session-level "Commits" bullet) with the new rule and revert instructions.
3. Set branch protection required checks (repository owner, GitHub settings).
4. First PR: this rule change itself, merged after CI.

## F. Checklist
- [ ] Owner decision
- [ ] Rule docs updated
- [ ] Required checks on main
- [ ] First PR merged through CI

## G. Expected deliverables
Modified: `docs/invariants/processes.md`, `AGENTS.md`, GitHub branch protection.

## H. Testing and validation
- A PR with a failing test cannot be merged; a clean one can.

## I. Dependencies and integration
- **Depends on:** owner decision.
- **Feeds:** all later A4 steps.

## J. Definition of done
Rule changed and protection active, or owner decides to keep the current rule and accept the C1 risk (recorded).
