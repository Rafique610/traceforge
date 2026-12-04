# tfa4-070 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T10:27:18Z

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
Config: free_shipping_over 50.00 -> 0.00. decoy_function holds (shipping_fee is a near-duplicate setting, correct); ambiguous_evidence and the pair with tfa4-069 hold. Graph distance is none because codeintel does not link Settings fields to their readers; graph tags judged from the code.

## Bias audit
semantic: 'every order ships free' describes the threshold by meaning
lexical_overlap=0.17 graph_distance=None semantic_similarity=0.484
