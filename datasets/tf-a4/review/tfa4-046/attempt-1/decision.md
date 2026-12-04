# tfa4-046 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T09:38:50Z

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
Mutation swaps the branches in shipping_fee. semantic_similarity, graph_leads_to_cause and test_link_toward (two visible quote tests fail) hold.

## Bias audit
semantic: 'small orders delivered free ... over 50 charged' describes the inverted threshold
lexical_overlap=0.5 graph_distance=1 semantic_similarity=0.422
