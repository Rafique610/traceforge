# tfa4-094 attempt 1: REJECT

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
Config: the starter meter name api_calls -> api_call, so reported calls never match. Reproduces, gold fix clean; identifier_overlap holds. config_precedence does not: no second config source is involved, the shipped file simply has a typo. Graph distance is none because codeintel does not link the rate file to its readers; graph tags judged from the code. Decoys for rate-file faults are the other plans' near-duplicate keys, which are correct.

## Rejection reason (to the builder)
Challenge tag false: config_precedence needs the fault to depend on which configuration source wins (ADR 0004 §3.3); here the shipped rate file has a misspelt meter key and no other source is involved. Only identifier_overlap remains, so §3.2 also fails. Fix: replace the tag (e.g. misleading_semantic: the usage endpoint accepts every report).

## Bias audit
lexical: 'calls' and 'usage endpoint' point at the api_calls meter
lexical_overlap=0.33 graph_distance=None semantic_similarity=None
