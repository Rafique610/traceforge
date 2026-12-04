# tfa4-042 attempt 1: ACCEPT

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
Mutation reached(qty, tiers).unit -> tiers[0].unit in volume.price. dynamic_relationship (registry lookup), decoy_function (graduated.price and flat.price are near-duplicate names, correct, off path), indirect_dependency hold. Pair a4-volume-rate is checked again with tfa4-063.

## Bias audit
semantic: 'volume discount on the rate card is never applied' describes the scheme by meaning; registry dispatch hides it from the graph
lexical_overlap=0.0 graph_distance=None semantic_similarity=0.185
