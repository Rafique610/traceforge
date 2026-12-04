# tfa4-047 attempt 1: REJECT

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
Mutation sums unit prices instead of order_total in get_order; reproduces, gold fix clean, hidden tests test the contract. semantic_similarity and decoy_function (get_order_total and order_total, correct, off path) hold. graph_misleads does not: the reproducer's route anchor is the gold itself.

## Rejection reason (to the builder)
Challenge tag false: graph_misleads needs the graph from the evidence to lead away from the cause (ADR 0004 §3.3). The reproducer requests GET /orders/{id}, whose handler get_order is the gold (graph distance 0). Fix: drop or replace the tag (two others remain), or change the evidence so the anchor is elsewhere.

## Bias audit
structural: the reproducer requests GET /orders/{id}, whose handler is the gold (distance 0)
lexical_overlap=0.5 graph_distance=0 semantic_similarity=0.405
