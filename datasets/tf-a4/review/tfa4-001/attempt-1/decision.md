# tfa4-001 attempt 1: ACCEPT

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
Mutation replaces unit_count(items) with len(items) in order_average_price; traced GET /orders/{id}/total -> get_order_total -> order_average_price. Gold file/symbol on that path, distance 1 correct. Tags: decoy_function holds (pricing.average_unit_price is a near-duplicate name, correct code, a callee outside the dependency path); identifier_overlap holds (reproducer field name); pair a4-per-piece-wrong with tfa4-031 (unit_count) shares the per-piece symptom with a different cause. Hidden tests check mixed lines and many pieces (contract). Visible test_order_total_endpoint also fails on the faulty tree. Leak scan: only the shared sqlite:// test input.

## Bias audit
combination: the reproducer reads the JSON field average_unit_price (all gold sub-tokens) from GET /orders/{id}/total, whose handler is 1 hop from the gold: lexical + structural
lexical_overlap=0.33 graph_distance=1 semantic_similarity=0.284
