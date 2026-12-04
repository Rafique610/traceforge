# tfa4-072 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T10:27:18Z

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
Config: max_discount_pct 30 -> 50. decoy_function holds (discount_pct and apply_discount share the name, correct); semantic_similarity holds. Graph distance is none because codeintel does not link Settings fields to their readers; graph tags judged from the code.

## Bias audit
semantic: 'take half off ... no promotion may exceed 30 percent' describes the cap; lexical 0.0
lexical_overlap=0.0 graph_distance=None semantic_similarity=0.373
