# tfa4-016 attempt 1: ACCEPT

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
Mutation status != 'cancelled' -> == 'issued' in the duplicate check of assemble.build_draft. test_link_toward holds (visible test_a_month_is_billed_once_until_the_earlier_invoice_is_dropped fails); identifier_overlap holds. Hidden tests cover a paid month and an open December draft.

## Bias audit
lexical: the log 'draft 1 ... draft 2' and step 'build its November invoice' give both gold tokens (lexical 1.0)
lexical_overlap=1.0 graph_distance=1 semantic_similarity=0.438
