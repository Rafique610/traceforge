# tfa4-034 attempt 1: ACCEPT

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
Mutation swaps wanted and left in the OutOfStock message. misleading_semantic holds (the warning itself misleads); vocabulary_mismatch holds (shelf/units vs OutOfStock); indirect_dependency holds (create_order -> inventory.reserve -> OutOfStock). Lexical 0.33 comes only from 'of'.

## Bias audit
semantic: 'asked for fewer units than were on the shelf, yet refused' describes swapped figures; no out/stock token
lexical_overlap=0.33 graph_distance=None semantic_similarity=0.197
