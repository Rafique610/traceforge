# tfa4-091 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T10:44:52Z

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
Config: default grace_days 3 -> 30 (the staging desk has no deployment file). state_boundary_async and semantic_similarity hold. Graph distance is none because codeintel does not link the rate file to its readers; graph tags judged from the code. Decoys for rate-file faults are the other plans' near-duplicate keys, which are correct.

## Bias audit
semantic: 'three weeks overdue still get no reminder' describes a long grace
lexical_overlap=0.33 graph_distance=None semantic_similarity=None
