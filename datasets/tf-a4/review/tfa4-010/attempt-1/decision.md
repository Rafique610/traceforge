# tfa4-010 attempt 1: ACCEPT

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
Mutation > -> >= in dunning/due.is_late; traced POST /dunning/run -> chase -> to_chase -> is_late, distance 3 correct. test_link_toward holds (visible test_nothing_goes_out_on_the_last_day_of_grace fails); indirect_dependency holds; semantic_similarity accepted as a judgement (the text paraphrases the rule closely) though its cosine 0.416 is mid-range for this batch. Lexical 0.5 comes only from 'is'. Hidden tests vary the configured grace.

## Bias audit
semantic: 'first payment reminder one day before the grace period is over' paraphrases the lateness rule; only 'grace' is shared with the code
lexical_overlap=0.5 graph_distance=2 semantic_similarity=0.416
