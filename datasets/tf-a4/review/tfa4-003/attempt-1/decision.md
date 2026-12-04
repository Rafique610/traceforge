# tfa4-003 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-03T18:14:04Z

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
Mutation drops .upper() in discount_pct; traced GET /orders/{id}/quote -> get_order_quote -> quote -> discount_pct, distance 2 correct. Tags: vocabulary_mismatch holds ('promotion code', 'small letters' vs coupon/discount_pct/upper); decoy_function holds (parse_codes also folds case and apply_discount shares the name, neither faulty nor on the causal chain; visible test_coupon_codes_parse_case_insensitively fails and points at parse_codes); pair a4-code-unknown with tfa4-019 (parse_codes) shares the unknown-code symptom with a different cause. Leak review: lab/shop_api/CONTRACT.md names discount_pct as an API response field in the clean lab, accepted (not added by the fault).

## Bias audit
structural: no gold sub-token in the evidence (lexical 0.0); the reproducer requests GET /orders/{id}/quote, whose handler reaches discount_pct in 2 hops
lexical_overlap=0.0 graph_distance=1 semantic_similarity=0.406
