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
| Status | DONE: owner decided on 2 Dec 2026 to keep direct pushes to `main` (no feature-branch/PR workflow); rubric C1 risk accepted and recorded in §K |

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
- [x] Owner decision (2 Dec 2026: keep direct pushes to `main`; PR workflow not adopted)
- [x] Rule docs: unchanged in substance (`processes.md`/`AGENTS.md` already say direct to `main`); `processes.md` notes the decision
- [x] Required checks on main: NOT required (they would block authorised direct pushes); CI still runs on every push, verified by Rafique (task in §K)
- [x] First PR merged through CI: not applicable

## G. Expected deliverables
Modified: `docs/invariants/processes.md`, `AGENTS.md`, GitHub branch protection.

## H. Testing and validation
- A PR with a failing test cannot be merged; a clean one can.

## I. Dependencies and integration
- **Depends on:** owner decision.
- **Feeds:** all later A4 steps.

## J. Definition of done
Rule changed and protection active, or owner decides to keep the current rule and accept the C1 risk (recorded).

## K. Decision record (2 Dec 2026)

**The conflict (unchanged facts).** A4 §3 asks for "a complete GitHub repository with a meaningful commit history from every member, using branches and pull requests for major changes"; rubric C1 (2 marks) checks "branches and pull requests used for major changes". `processes.md` and `AGENTS.md` say "No pull requests and no step branches".

**Decision (owner, 2 Dec 2026):** this project keeps **direct pushes to `main`**. No feature branches or PRs are required, and none are created for the A4 changes. A feature-branch/PR proposal was drafted on 2 Dec and **not adopted**.

**Consequences and safeguards:**
- **Rubric C1 risk accepted:** the "branches and pull requests" part of C1 (2 marks) may score below full. The repo already contains two merged PRs (#1, #2, 19 Nov 2026), which are reported as they are; no history is rewritten.
- **Commit hygiene stays:** one commit per approved unit, meaningful subjects under 72 characters, and tests plus a secret scan of the staged diff before every push.
- **No destructive Git operations:** no force-push, no history rewrite.
- **Member credit:** Taha commits under his own git author name even when pushing from Rafique's account. Credit for past commits comes from task records (`TEAM_WORK_DISTRIBUTION.md`).
- **CI:** CI runs on every push to `main` and on any future PR. No required status checks, branch-protection rules or rulesets may block authorised direct pushes. Rafique owns the repository settings and verifies CI.

**Revert:** if the owner later wants PRs, that is a new decision; the 2 Dec draft (major changes via branch + PR, CI required, no squash merges) was never committed and would be re-written into `processes.md`.
