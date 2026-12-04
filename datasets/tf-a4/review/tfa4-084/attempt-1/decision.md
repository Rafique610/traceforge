# tfa4-084 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T10:35:09Z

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
Config: worker db_name shop -> shop_db. decoy_function holds (db_user and db_host are near-duplicate settings, correct); indirect_dependency holds; pair c-wrong-database with tfa4-040 holds (same symptom, code cause). Graph distance is none because codeintel does not link settings to their readers; graph tags judged from the code.

## Bias audit
lexical: the log names database 'shop_db', the db_name value
lexical_overlap=0.75 graph_distance=None semantic_similarity=0.557
