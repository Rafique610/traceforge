# tfa4-112 attempt 1: ACCEPT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T11:00:24Z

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
Config: DEFAULT_FILE defaults.toml -> default.toml, so the shipped rates are never loaded and code defaults win. config_precedence (same reading as tfa4-088), misleading_semantic hold; pair c-plan-unknown with tfa4-104 holds (same 422, different cause). Graph distance is none because codeintel does not link compose variables or the defaults file to their readers; graph tags judged from the code.

## Bias audit
combination: 'unknown plan' and 'no tax' together, with 'the file is present in the image', point at the defaults file lookup
lexical_overlap=0.5 graph_distance=None semantic_similarity=0.071
