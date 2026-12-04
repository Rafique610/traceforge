# tfa4-007 attempt 1: ACCEPT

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
Mutation deletes floor = ceil in schemes/graduated.price; traced draft_invoice -> build_draft -> priced_lines -> lookup(scheme) -> graduated.price, distance 3 correct. dynamic_relationship holds (decorator registry filled by import_module; codeintel finds no path, graph distance none); indirect_dependency holds (3 hops). Hidden tests cover three tiers and another meter. Visible stepped-tier tests also fail. Leak review: 'price' matches are the generic word in shop_api docs, accepted.

## Bias audit
semantic: the clue is the meaning 'past the free allowance ... several times the rate-card amount' (stepped pricing); lexical 0.0 and the static graph does not reach price (registry)
lexical_overlap=0.0 graph_distance=None semantic_similarity=0.178
