# tfa4-081 attempt 1: REJECT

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
Config: max_retries 3 -> 30; reproduces, gold fix clean, test_link_toward holds. shared_utility does not hold: max_retries is read by one caller only (consume_once); it flows into the shared with_backoff helper, but the faulty item itself is not shared. Graph distance is none because codeintel does not link settings to their readers; graph tags judged from the code.

## Rejection reason (to the builder)
Challenge tag false: shared_utility needs the fault to sit in something several callers use (ADR 0004 §3.3). max_retries is read only by consume_once; with_backoff is shared but correct. Fix: replace the tag (only test_link_toward remains, so §3.2 also fails).

## Bias audit
lexical: log 'retry attempt 17 failed' names the retry mechanism
lexical_overlap=0.25 graph_distance=None semantic_similarity=0.162
