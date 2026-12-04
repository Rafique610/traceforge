# tfa4-067 attempt 1: REJECT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T10:13:14Z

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
Faults: BILLING_CONFIG_FILE pointing at a missing file in compose and to_cents quantizing to 0.1. Each partial fix leaves the reproducer red; the other five tags hold. decoy_function does not: billing/money.py has only to_cents and add_up, and no other billing symbol is a near-duplicate of to_cents.

## Rejection reason (to the builder)
Challenge tag false: decoy_function needs a near-duplicate name off the causal chain (ADR 0004 §3.3); no billing symbol is a near-duplicate of to_cents (add_up is not), and the config key has no look-alike either. Fix: drop the tag (five remain) or replace it.

## Bias audit
combination: the 422 log on POST /accounts (config path) plus 'rounded to ten cents' (money helper)
lexical_overlap=0.4 graph_distance=2 semantic_similarity=0.148
