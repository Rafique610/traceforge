# P6-S11 — Human evaluation with external raters

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 11 |
| Task ID | P6-S11 |
| Primary owner | Claude (protocol, materials, agreement analysis) (reassigned 2 Dec 2026, ADR 0004 §7) |
| Supporting | Muhammad Rafique, Taha Ahmed (recruit, brief and collect the external raters; they never rate) |
| Priority | High (needs calendar time; start recruiting in week 1) |
| Effort | 1.5 days of work + rater time (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
A sample of generated diagnoses and reports rated by at least two people against written criteria, with agreement reported, and an LLM judge checked against those ratings. Rubric: D6 (3). Replaces the informal usefulness study in P6-S04 (D29) as the A4 human evaluation; that study may run alongside with the same raters.

## C. Prerequisites
- Recorded runs from P6-S05's locked subset. Two raters who are not the authors (classmates) agree to take part; recruiting is a human step.

## D. Technical background
- **Sample:** ~40 items, stratified by outcome class and by correct/incorrect, chosen with a fixed seed; raters blind to condition and correctness label.
- **Criteria (written rubric, 1 to 5 or binary):** correctness of the stated root cause, groundedness (every claim traceable to cited evidence), usefulness to an engineer, clarity.
- **Agreement:** Cohen's kappa (binary) or weighted kappa / Krippendorff's alpha (ordinal), with CI by bootstrap.
- **LLM judge:** same rubric prompt, same items; report judge vs each human and vs consensus. Use the judge elsewhere only if agreement is at least as high as human-human.

## E. Implementation instructions
1. `docs/research/human-eval-rubric.md` with criteria and examples.
2. Sampler script with seed; export items as a rating sheet (no condition labels).
3. Collect ratings; store raw sheets in `results/a4/human_eval/`.
4. Agreement script (kappa/alpha + bootstrap CI).
5. LLM-judge run and comparison table.
6. Record rater consent and that no personal data is stored beyond initials.

## F. Checklist
- [ ] Raters recruited
- [ ] Rubric written
- [ ] Sample drawn with seed
- [ ] Ratings collected
- [ ] Agreement computed
- [ ] LLM judge compared
- [ ] Results table

## G. Expected deliverables
New: rubric doc, sampler, agreement script, `results/a4/human_eval/`.

## H. Testing and validation
- Agreement script tested on known-kappa data.
- Re-running sampler with the seed gives the same items.

## I. Dependencies and integration
- **Depends on:** P6-S05 runs.
- **Feeds:** P6-S04 (paper, AI card), P6-S12.

## J. Definition of done
Two external raters, agreement and judge comparison reported; owner approved.
