# tfa4-038 attempt 1: REJECT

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
Mutation replaces raise OrderNotFound with return in confirm_order; reproduces, gold fix clean, hidden tests test the contract. state_boundary_async, ambiguous_evidence and the pair a4-silent-drop (checked again with tfa4-050) hold. test_link_away does not: the visible test that fails points straight at the cause.

## Rejection reason (to the builder)
Challenge tag false: test_link_away needs the visible tests to point away from the cause (ADR 0004 §3.3). Here the only failing visible test, test_unknown_order_is_dead_lettered, names the removed raise in confirm_order, so it points toward it. Fix: retag to test_link_toward (which holds) or drop it; three other tags remain.

## Bias audit
lexical: the failing visible test test_unknown_order_is_dead_lettered names the removed behaviour; lexical 1.0 on 'confirmed/order'
lexical_overlap=1.0 graph_distance=1 semantic_similarity=0.434
