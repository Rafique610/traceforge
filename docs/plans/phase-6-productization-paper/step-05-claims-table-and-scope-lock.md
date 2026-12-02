# P6-S05 — A4 claims table and scope lock

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 5 |
| Task ID | P6-S05 |
| Primary owner | Muhammad Rafique |
| Supporting | Muhammad Ruhan Kamran (approves); runs are executed by Claude (reassigned 2 Dec 2026, ADR 0004 §7) |
| Priority | Highest (A4, first step) |
| Effort | 1 day (ASSUMPTION) |
| Status | NEEDS REVIEW (run subset decided 30 Nov: G1 on 65 more test cases, Ruhan runs; ADR 0004 and cuts still open. 2 Dec: superseded by ADR 0004 when accepted; all evaluation runs are executed by Claude) |

## B. Objective
Write down, before any new run or paper text, every result the A4 submission will claim, and how each one is regenerated. Every later A4 step works from this table. Rows that cannot be regenerated are cut, not caveated. Source: `docs/research/a4-council-plan.md`.

## C. Prerequisites
- Submission and demo dates known (ask the owner; not in the docs).
- Current results on disk: `results/retrieval`, `results/rc2`, `results/p5s04`, `results/analysis`.

## D. Technical background
- **Rubric gates:** evaluators re-run at least one metric live (Stage D); unverifiable results cost up to -10 and can zero the paper; R&D needs repeated runs as mean ± SD with significance tests (E2, E3).
- **Variation source:** temperature-0 replicates and deterministic retrieval give zero variance, so "3 seeds" alone is meaningless. Pick one per claim and write it in the row: (a) 3+ disjoint splits of the frozen test set, (b) paired case-level bootstrap (already the P5-S02 design), (c) sampling at T>0 with fixed seeds where the provider supports it.
- **Dataset size (D1):** frozen test split = 151 cases (67 application_code, 60 configuration, 12 runtime_dependency, 12 insufficient_evidence); meets >=100 for retrieval and diagnosis. Repair applies only to the 127 repairable cases.
- **Volume:** a full 2x2 x 3 replicates over 151 cases is ~1,800 sandboxed runs. P5-S03 reached 35 sites; extending on AxForge needs unapproved spend. Local Qwen2.5-Coder-7B on 6 GB VRAM is the zero-cost option but its seconds per case and usable context are unmeasured.

## E. Implementation instructions
1. Create `docs/research/a4-claims.md` with one row per claim: claim id, statement, AI component, metric, dataset + sha256, condition(s), model + prompt version, variation method, command that regenerates it, output path, owner, status (have / to run / cut).
2. Fill rows for what already exists (retrieval E1, P5-S06 benchmark, RC1 2x2 at 35 sites, BugsInPy 14 bugs, P5-S04 model comparison n=12).
3. Measure on 3 dev cases: wall seconds per case for local Qwen (diagnosis only and diagnosis+repair), and its usable context. Record the numbers.
4. From those numbers and the dates, lock the A4 run subset (cases x conditions x variation) that finishes with at least 3 days of margin. Write it as a decision with the arithmetic.
5. Decide which model backs the A4 factorial runs (local Qwen vs owner-approved AxForge extension). If this changes the research design, write an ADR.
6. Mark the single live re-run metric (expected: retrieval table, P6-S07).
7. List what is cut (see council plan) and update those step Status lines to CUT with a one-line reason, after owner approval.

## F. Checklist
- [x] Dates recorded (owner: no fixed dates, complete tasks in order)
- [x] `docs/research/a4-claims.md` with every planned claim
- [x] Variation method chosen per claim (clustered bootstrap over 35 groups + exact McNemar)
- [x] Local model seconds per case measured (reused P5-S04: 275.6 s median; no new run, no model installed)
- [x] Run subset locked with arithmetic (owner 30 Nov: G1 on 65 more test cases, ~8 h, free tier, Ruhan runs)
- [ ] Model decision (ADR 0004 if the free tier is approved as official)
- [x] Live re-run metric named (C1 retrieval)
- [ ] Cut list approved and applied

## G. Expected deliverables
New: `docs/research/a4-claims.md`; ADR if the model or design changes. Modified: Status lines of cut steps.

## H. Testing and validation
- Every "have" row's command is run once and reproduces its number.
- The locked subset's estimated runtime is shown next to measured per-case times.

## I. Dependencies and integration
- **Depends on:** nothing new.
- **Feeds:** every other A4 step, especially P5-S02, P5-S03, P6-S07, P6-S12, P6-S04.

## J. Definition of done
Claims table committed, run subset and model decided, owner approved.
