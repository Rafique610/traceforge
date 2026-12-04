# tfa4-086 attempt 1: REJECT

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
Config: max_retries -> -1; reproduces, gold fix clean. generic_error and misleading_semantic ('AssertionError: unreachable' suggests a code bug) hold. shared_utility does not hold: max_retries is read by one caller only (consume_once); it flows into the shared with_backoff helper, but the faulty item itself is not shared. Graph distance is none because codeintel does not link settings to their readers; graph tags judged from the code.

## Rejection reason (to the builder)
Challenge tag false: shared_utility needs the fault to sit in something several callers use (ADR 0004 §3.3). max_retries is read only by consume_once; with_backoff is shared but correct. Fix: replace the tag (or drop it; two others remain).

## Bias audit
lexical: the log 'failed after -1 retries' shows the bad value
lexical_overlap=0.5 graph_distance=None semantic_similarity=0.141
