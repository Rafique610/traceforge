# tfa4-104 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T10:54:25Z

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
Config: [plans.team] -> [plans.teams]. identifier_overlap and graph_leads_to_cause hold; visible shipped-file test fails. Pair c-plan-unknown is checked again when its partner is reviewed. Graph distance is none because codeintel does not link the rate file or compose variables to their readers; graph tags judged from the code.

## Bias audit
lexical: the 422 'unknown plan team' names the plan key
lexical_overlap=0.33 graph_distance=None semantic_similarity=None
