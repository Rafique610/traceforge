# tfa4-095 attempt 1: ACCEPT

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
Config: starter paid tier up_to 10000 -> 1000. decoy_function, misleading_semantic and indirect_dependency hold. Graph distance is none because codeintel does not link the rate file to its readers; graph tags judged from the code. Decoys for rate-file faults are the other plans' near-duplicate keys, which are correct.

## Bias audit
semantic: 'pay nothing for extra calls, however many' describes the overlapping tier bound
lexical_overlap=0.33 graph_distance=None semantic_similarity=None
