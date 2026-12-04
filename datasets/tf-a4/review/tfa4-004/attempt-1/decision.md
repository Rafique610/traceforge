# tfa4-004 attempt 1: REJECT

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
Mutation items[0] -> items[-1] in order_headline reproduces, gold fix clean, hidden tests test the contract, graph_leads_to_cause holds (route handler 1 hop). vocabulary_mismatch does not hold across the model-visible inputs: the incident says 'titled' but the reproducer (model-visible) reads body['headline'].

## Rejection reason (to the builder)
Admission rule §3.2: vocabulary_mismatch is false. The model-visible reproducer asserts on the field 'headline', the distinctive token of the gold order_headline, so the evidence does not use different vocabulary. Only graph_leads_to_cause holds. Fix: retag (identifier_overlap would hold) or make the reproducer not name the field.

## Bias audit
lexical: the reproducer asserts on the JSON field headline, the gold's distinctive sub-token, from GET /orders/{id}/total
lexical_overlap=0.5 graph_distance=1 semantic_similarity=0.403
