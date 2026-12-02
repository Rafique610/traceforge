# P6-S12 — A4 error analysis

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 12 |
| Task ID | P6-S12 |
| Primary owner | Claude (reassigned 2 Dec 2026, ADR 0004 §7) |
| Supporting | Muhammad Rafique, Taha Ahmed (fixes) |
| Priority | Medium |
| Effort | 1.5 days (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
Categorise every failure in the A4 runs by cause, with examples and the fix applied or planned. Rubric: D4 (2); feeds the paper's error analysis and threats to validity.

## C. Prerequisites
- A4 runs from the P6-S05 subset, P6-S10 robustness results, P6-S11 ratings. A3 analysis `results/analysis/a3_failure_analysis.md` (7 categories) as the starting taxonomy.

## D. Technical background
- Reuse the A3 categories; add new ones only when at least 2 failures need them.
- Each failure gets: case id, condition, component where it failed (retrieval miss, wrong class, wrong target, patch rejected by policy, visible tests fail, hidden tests fail, abstained wrongly, provider failure), evidence, category, fix status (fixed in code + commit, planned, won't fix + reason).

## E. Implementation instructions
1. Script that lists every non-success record from the locked runs with its component of failure (deterministic from the run record).
2. Manual categorisation in `results/analysis/a4_failure_analysis.md`; the other member checks a random 20%.
3. Table: count per category per condition; 1 to 2 worked examples per category.
4. Fixes: link each "fixed" to its commit; re-run the affected cases only if P6-S05 allows it (otherwise list as planned).

## F. Checklist
- [ ] Failure listing script
- [ ] All failures categorised
- [ ] 20% second check
- [ ] Counts table + examples
- [ ] Fix status for each category

## G. Expected deliverables
New: listing script, `results/analysis/a4_failure_analysis.md`.

## H. Testing and validation
- Every non-success record appears exactly once.
- Category counts sum to total failures.

## I. Dependencies and integration
- **Depends on:** P5-S03 (A4 subset), P6-S10, P6-S11.
- **Feeds:** P6-S04.

## J. Definition of done
All failures categorised and checked; owner approved.
