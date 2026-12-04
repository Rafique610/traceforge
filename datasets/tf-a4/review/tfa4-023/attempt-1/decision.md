# tfa4-023 attempt 1: ACCEPT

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
Mutation _ON_ENTER.get(target) -> get(action) in lifecycle.advance, so neither _set_due nor _refund runs. dynamic_relationship holds (dict dispatch); test_link_away holds (failing visible tests are the dunning and billed-once tests, pointing away from advance); combined_clues holds; pair a4-credit-not-restored with tfa4-024 holds (same symptom, different cause).

## Bias audit
combination: two linked symptoms (no credit back, no due date) point at the shared transition hook; the static graph runs 5 hops through the hook table
lexical_overlap=0.0 graph_distance=5 semantic_similarity=0.356
