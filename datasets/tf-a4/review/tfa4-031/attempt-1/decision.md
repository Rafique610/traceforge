# tfa4-031 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T09:26:21Z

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
Mutation sum of quantities -> len(items) in unit_count. shared_utility holds (piece count and per-piece average both use it; two visible tests fail); identifier_overlap holds; pair a4-per-piece-wrong with tfa4-001 holds (same symptom, different cause).

## Bias audit
combination: 'piece count' shares count with unit_count (lexical) and the total route is 1 hop away
lexical_overlap=0.5 graph_distance=1 semantic_similarity=0.294
