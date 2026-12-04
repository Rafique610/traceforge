# tfa4-012 attempt 1: ACCEPT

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
Mutation ROUND_HALF_UP -> ROUND_DOWN in money.to_cents. shared_utility holds (rating, credit, tax); test_link_toward holds (visible test_half_a_cent_rounds_upward fails); indirect_dependency holds (route -> build_draft -> priced_lines -> to_cents). Hidden tests use other quantities and plans.

## Bias audit
semantic: 'a cent short ... never a cent over' describes truncation; no gold token in the evidence (lexical 0.0)
lexical_overlap=0.0 graph_distance=2 semantic_similarity=0.209
