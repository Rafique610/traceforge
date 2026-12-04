# tfa4-014 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T08:08:24Z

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
Mutation status 'issued' -> 'draft' in dunning/due.to_chase. Pair with tfa4-013 holds. test_link_toward holds (visible dunning tests in test_reminders.py fail on the faulty tree); graph_leads_to_cause holds (distance 1). Hidden tests check several overdue customers and that drafts are not chased.

## Bias audit
structural: the reminder run route reaches to_chase in 1 hop; no gold token in the evidence
lexical_overlap=0.0 graph_distance=1 semantic_similarity=0.327
