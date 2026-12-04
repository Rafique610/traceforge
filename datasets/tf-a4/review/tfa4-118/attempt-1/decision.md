# tfa4-118 attempt 1: REJECT

Reviewer: Claude (claude-opus-5-5), 2026-12-04T11:12:45Z

## Steps
- reproduction: PASS: builder verify on this machine: reproducer shows the symptom x3 on the unchanged tree with the dependency stopped (live_runtime ok)
- root_cause: PASS
- gold_location: PASS (n/a: control, no gold location)
- diagnosis_label: PASS
- repair_validation: PASS (n/a: control, no patch)
- regression_predefined: PASS: visible suite green on the unchanged tree
- regression_hidden: PASS (n/a: control, no hidden tests)
- leakage_audit: PASS

## Review note
Runtime control: lab_db stopped, nothing injected; verify brings the stack up with it stopped and the symptom shows. Expected diagnosis runtime_dependency. generic_error holds. decoy_function does not: a control has no cause symbol, so no near-duplicate name can exist.

## Rejection reason (to the builder)
Challenge tag false: decoy_function needs a near-duplicate of the cause's name off the causal chain (ADR 0004 §3.3); in a runtime control there is no cause symbol to duplicate. Only generic_error remains, so §3.2 also fails. Fix: replace the tag (e.g. misleading_semantic: the quote page invites blaming quote code).

## Bias audit
lexical: log names the psycopg connection refusal
lexical_overlap=none graph_distance=None semantic_similarity=none
