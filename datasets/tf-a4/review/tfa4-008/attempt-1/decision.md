# tfa4-008 attempt 1: ACCEPT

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
Mutation drops the account filter from the repeat check in record_once; traced POST /usage -> take_usage -> record_once, distance 1 correct. test_link_toward holds (visible test_two_accounts_may_reuse_an_event_identifier fails on the faulty tree and names the mechanism); ambiguous_evidence holds (success replies and an 'ignored as repeat' log for an account that never sent before: client reuse vs server dedupe). Hidden tests check acceptance for a second account and a true repeat.

## Bias audit
combination: log line 'usage event ... repeated for account 2, ignored' (lexical) plus POST /usage, whose handler is 1 hop from record_once (structural)
lexical_overlap=0.0 graph_distance=1 semantic_similarity=0.318
