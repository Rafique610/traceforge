# tfa4-024 attempt 1: REJECT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T09:15:48Z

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
Mutation cr_bal + credit -> credit in credits.give_back; reproduces, gold fix clean, hidden tests test the contract; pair with tfa4-023 and combined_clues hold. decoy_function does not hold: the only nearby names are _refund (on the dependency path) and spend (not a near-duplicate of give_back).

## Rejection reason (to the builder)
Challenge tag false: decoy_function needs a near-duplicate name off the causal chain (ADR 0004 §3.3). _refund is on the dependency path and spend is not a name near-duplicate of give_back. Fix: drop the tag (similar_symptom_pair and combined_clues remain) or replace it with one that holds.

## Bias audit
semantic: 'part of the balance they had before is gone' describes overwriting instead of adding
lexical_overlap=0.5 graph_distance=3 semantic_similarity=0.523
