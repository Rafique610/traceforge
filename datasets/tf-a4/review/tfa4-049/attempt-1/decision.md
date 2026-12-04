# tfa4-049 attempt 1: ACCEPT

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
Mutation attempt == retries -> retries - 1 in with_backoff. shared_utility (jobs and connect both affected, both named in the incident), semantic_similarity and test_link_toward (visible backoff and retry tests fail) hold.

## Bias audit
semantic: 'one try earlier than configured' for both jobs and start-up describes an off-by-one in the shared retry loop
lexical_overlap=0.0 graph_distance=2 semantic_similarity=0.273
