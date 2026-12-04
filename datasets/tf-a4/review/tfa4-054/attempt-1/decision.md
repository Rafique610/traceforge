# tfa4-054 attempt 1: REJECT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T09:59:39Z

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
Reviewed as it stood (tags edited before the first review). Mutation swaps to and body in emails.deliver's log call; reproduces, gold fix clean. vocabulary_mismatch and indirect_dependency hold. decoy_function does not: no worker symbol is a near-duplicate of deliver.

## Rejection reason (to the builder)
Challenge tag false: decoy_function needs a near-duplicate name off the causal chain (ADR 0004 §3.3); no worker symbol (render_confirmation, confirm_order, dead_letter...) is a near-duplicate of deliver. Fix: drop the tag (two remain) or replace it.

## Bias audit
semantic: 'the mail record lists the whole message text as the recipient' describes swapped log arguments; lexical 0.0
lexical_overlap=0.0 graph_distance=2 semantic_similarity=0.27
