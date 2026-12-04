# tfa4-018 attempt 1: ACCEPT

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
Mutation drops TypeError from the except tuple in queue.parse_job. generic_error holds; combined_clues holds; indirect_dependency holds (main -> consume_once -> pop_job -> parse_job). Hidden tests use a list payload and an object order id.

## Bias audit
combination: the TypeError text 'int() ... NoneType' (lexical, matches int(job['order_id'])) plus the worker loop reaching parse_job in 3 hops
lexical_overlap=0.5 graph_distance=3 semantic_similarity=0.453
