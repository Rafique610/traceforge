# tfa4-011 attempt 1: ACCEPT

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
Mutation removes the min(cr_bal, subtotal) cap in credits.spend and adds a comment claiming the caller caps. Path draft_invoice -> build_draft -> spend. misleading_comment holds (comment added by the fault, model-visible); combined_clues holds; indirect_dependency holds (2 hops). Hidden tests cover carry-over and the team plan. Visible test_leftover_credit_stays_for_the_following_month also fails.

## Bias audit
combination: log 'total -30.00' and 'prepaid balance' (semantic, credit balance) plus the invoice route 2 hops from spend (structural)
lexical_overlap=0.0 graph_distance=2 semantic_similarity=0.439
