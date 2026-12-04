# tfa4-002 attempt 1: REJECT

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
Fault (float(total) instead of str(total) in the confirmation job) reproduces and the gold fix is clean; hidden tests test the contract. graph_misleads holds (the log anchors on worker.emails, a wrong neighbour). vocabulary_mismatch does not hold: the incident's 'Order confirmation' and 'Total charged' are the gold's own tokens (lexical overlap 0.5) and the field name total.

## Rejection reason (to the builder)
Admission rule §3.2 (at least two true challenge tags): vocabulary_mismatch is false. The incident text uses the gold's own words ('Order confirmation', 'Total charged' = job key total; lexical overlap 0.50). Only graph_misleads holds. Fix: replace the tag with one that holds (e.g. identifier_overlap fits this evidence) or reword the incident so the code's terms do not appear.

## Bias audit
lexical: incident says 'Order confirmation emails' and 'Total charged'; the job key is total and the gold is OrderQueue.enqueue_confirmation
lexical_overlap=0.5 graph_distance=1 semantic_similarity=0.44
