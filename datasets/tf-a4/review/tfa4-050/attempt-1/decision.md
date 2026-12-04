# tfa4-050 attempt 1: ACCEPT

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
Mutation drops the dead_letter call in consume_once's give-up path. decoy_function holds (dead_letter and dead_queue are near-duplicate names, correct, off the path, and the symptom points at them); ambiguous_evidence holds; pair a4-silent-drop with tfa4-038 holds (same symptom, different cause).

## Bias audit
structural: the reproducer drives consume_once directly (1 hop)
lexical_overlap=0.0 graph_distance=1 semantic_similarity=0.32
