# tfa4-019 attempt 1: REJECT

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
Mutation drops strip() in coupons.parse_codes; reproduces, gold fix clean, hidden tests test the contract. Pair a4-code-unknown with tfa4-003 holds; combined_clues holds. decoy_function does not hold: discount_pct repeats the same normalisation but its name is not a near-duplicate of parse_codes.

## Rejection reason (to the builder)
Challenge tag false: decoy_function requires a near-duplicate name (ADR 0004 §3.3). discount_pct is a behavioural look-alike, not a name near-duplicate of parse_codes; no other shop_api symbol qualifies. Fix: drop the tag (similar_symptom_pair and combined_clues remain, so §3.2 still holds) or replace it with one that holds.

## Bias audit
combination: 'since the promotion list was edited' plus the reproducer's COUPON_CODES env and the /quote route (config + structural)
lexical_overlap=0.5 graph_distance=1 semantic_similarity=0.303
