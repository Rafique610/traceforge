# tfa4-082 attempt 1: REJECT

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
Config: connect_attempts 10 -> 0; reproduces, gold fix clean, state_boundary_async holds. shared_utility does not hold: connect_attempts is read by one caller only (connect_with_retry); it flows into the shared with_backoff helper, but the faulty item itself is not shared. Graph distance is none because codeintel does not link settings to their readers; graph tags judged from the code.

## Rejection reason (to the builder)
Challenge tag false: shared_utility needs the fault to sit in something several callers use (ADR 0004 §3.3). connect_attempts is read only by connect_with_retry; with_backoff is shared but correct. Fix: replace the tag (only state_boundary_async remains, so §3.2 also fails).

## Bias audit
semantic: 'dies immediately instead of waiting' describes zero connect attempts
lexical_overlap=0.25 graph_distance=None semantic_similarity=0.283
