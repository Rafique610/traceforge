# tfa4-051 attempt 1: ACCEPT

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
Mutation net*rate -> net + net*rate in levy.tax_on. indirect_dependency holds (route -> build_draft -> tax_on); decoy_function holds weakly (the tax_rate setting is a near-duplicate name, correct here, off the path); pair a4-tax-wrong with tfa4-060 holds (same symptom, config+code cause).

## Bias audit
lexical: 'tax figure ... charged on' gives both gold tokens (lexical 1.0)
lexical_overlap=1.0 graph_distance=2 semantic_similarity=0.325
