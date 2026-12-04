# tfa4-013 attempt 1: ACCEPT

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
Mutation timedelta(days=) -> timedelta(weeks=) in lifecycle._set_due. Path POST /invoices/{id}/issue -> advance -> _set_due. Pair a4-no-reminders with tfa4-014 (to_chase): same 'nothing sent, nothing failed' symptom, different cause. graph_misleads holds (the reminder-run anchors lead to dunning, not the issue path); ambiguous_evidence holds. Hidden tests check the due date for the shipped and a configured term.

## Bias audit
semantic: 'overdue ... not getting reminders' plus steps 'issue ... 18 days on'; the graph from the dunning route does not reach _set_due (distance none)
lexical_overlap=0.0 graph_distance=None semantic_similarity=0.463
