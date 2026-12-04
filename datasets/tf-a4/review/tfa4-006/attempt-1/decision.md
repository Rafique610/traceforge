# tfa4-006 attempt 1: ACCEPT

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
Mutation base * 2**attempt -> base * 2 * attempt in with_backoff; traced consume_once -> with_backoff. Tags: shared_utility holds (with_backoff is used by consume_once and connect_with_retry; hidden test covers both callers); graph_leads_to_cause holds (reproducer anchor 1 hop). Visible test_backoff_delays_double also fails. Lexical 0.5 comes only from the word 'with'.

## Bias audit
structural: the reproducer calls queue.consume_once directly, 1 hop from with_backoff; the incident words (pause, base) are semantic only
lexical_overlap=0.5 graph_distance=1 semantic_similarity=0.41
