# tfa4-025 attempt 1: ACCEPT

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
Mutation moves /100 outside money() in coupons.apply_discount, giving three decimals. indirect_dependency holds (route -> get_order_quote -> quote -> apply_discount); decoy_function holds (discount_pct shares the name, is correct and is off the dependency path; same reading as tfa4-003 in reverse).

## Bias audit
structural: the quote route reaches apply_discount in 1 hop from the reproducer anchor; lexical 0.0
lexical_overlap=0.0 graph_distance=1 semantic_similarity=0.444
