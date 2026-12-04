# tfa4-015 attempt 1: REJECT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T08:08:24Z

## Steps
- reproduction: PASS
- root_cause: PASS
- gold_location: PASS
- diagnosis_label: PASS
- repair_validation: PASS
- regression_predefined: PASS
- regression_hidden: PASS
- leakage_audit: PASS

## Review note
Mutation += -> = in usage/rollup.per_meter; reproduces, gold fix clean, hidden tests test the contract, ambiguous_evidence holds (dedupe, rollup or period could explain it). decoy_function does not hold: no symbol in the billing snapshot has a name close to per_meter.

## Rejection reason (to the builder)
Challenge tag false: decoy_function requires a near-duplicate name off the causal chain (ADR 0004 §3.3); no billing symbol has a name close to per_meter (the plausible wrong suspect, usage.intake.record_once, is not a name near-duplicate). With it removed only ambiguous_evidence holds, so §3.2 (two tags) also fails. Fix: replace with a tag that holds (vocabulary_mismatch fits: lexical overlap 0.00) or add a real decoy.

## Bias audit
semantic: 'many small batches ... billed for a fraction' describes overwritten sums; lexical 0.0
lexical_overlap=0.0 graph_distance=2 semantic_similarity=0.335
