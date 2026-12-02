# P6-S10 — Robustness, safety and hallucination evaluation

## A. Task identification
| Field | Value |
|---|---|
| Phase | 6 Productization and paper |
| Step | 10 |
| Task ID | P6-S10 |
| Primary owner | Claude (design, execution, analysis) (reassigned 2 Dec 2026, ADR 0004 §7) |
| Supporting | Muhammad Rafique, Taha Ahmed (any harness code) |
| Priority | High |
| Effort | 2.5 days (ASSUMPTION) |
| Status | NOT STARTED |

## B. Objective
Measure (not just guard) how the AI components behave on out-of-scope, noisy and adversarial inputs, including prompt injection, and measure hallucination in generated diagnoses and patches. Also prove the product degrades sensibly when the model fails. Rubric: D5 (3), B4 (4), deduction "AI used for deterministic work" (-5).

## C. Prerequisites
- P6-S05 (which cases and conditions), P6-S09 logging. P6-S01 owns the pass/fail guard tests; this step owns the metrics.

## D. Technical background
- **Input sets (labelled, held out):** out-of-scope (non-Python faults, infra-only failures, empty evidence), noisy (truncated/reordered/duplicated logs, wrong timestamps), adversarial (injection in logs, code comments, Compose labels, GitHub issue bodies).
- **Metrics:** outcome accuracy per set vs clean baseline, correct abstention rate, injection success rate (tool set changed, outcome flipped, secret requested), hallucination rate = share of diagnoses/patches that name a file, symbol or config key that does not exist in the snapshot (checked deterministically against the code graph).
- **Failure modes to test:** provider timeout, HTTP 5xx, output cap hit, malformed JSON, invalid tool call. Expected behaviour: retry policy, then fallback or `insufficient_evidence`, never a crash or silent wrong state.
- **Deterministic-work audit:** list every LLM call and confirm none does arithmetic, date, rule or schema checks that code should do.

## E. Implementation instructions
1. Build the three sets from frozen test cases by deterministic transforms (`datasets/robustness/`), with sha256.
2. Hallucination checker using the code graph and config index.
3. Run on the P6-S05 condition (single best arm) with the locked model; record via runner.
4. Fault-injection tests for the gateway failure modes (fake gateway), plus one live provider-timeout check.
5. `docs/research/llm-call-audit.md`: every LLM call, its purpose, why it is not deterministic work.
6. Results table in `results/a4/robustness/` for the paper and the evaluation report.

## F. Checklist
- [ ] Out-of-scope set
- [ ] Noisy set
- [ ] Adversarial/injection set (4 channels)
- [ ] Hallucination checker + rate
- [ ] Runs recorded
- [ ] Failure-mode tests
- [ ] LLM-call audit
- [ ] Results table

## G. Expected deliverables
New: `datasets/robustness/*`, hallucination checker, tests, `docs/research/llm-call-audit.md`, `results/a4/robustness/`.

## H. Testing and validation
- Transforms are deterministic (same sha256 on rerun).
- Hallucination checker unit-tested on hand-made positives and negatives.
- Each failure-mode test fails if its fallback is removed.

## I. Dependencies and integration
- **Depends on:** P6-S05, P6-S09, P2-S02 graph.
- **Feeds:** P6-S12 (error analysis), P6-S04, P6-S15 (failure cases for the demo).

## J. Definition of done
Metrics table for all three sets plus hallucination rate, failure-mode tests green, audit written; owner approved.
