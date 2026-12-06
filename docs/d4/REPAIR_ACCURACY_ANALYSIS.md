# Repair accuracy: why G1 verifies 51 of 106

This analysis covers the 6 December 2026 D4 results. It uses only existing run records: no model calls were made and the evaluation was not re-run.

- **Generator:** `scripts/tfa4_failure_taxonomy.py`.
- **Outputs:**
  - G1: `results/a4_ledger/failure_analysis/baseten_g1/` (`taxonomy.json` and `per_case.csv`);
  - G1 with retrieved-config grounding (G1+cfg): `results/a4_ledger/failure_analysis/baseten_g1_cfg/`.
- **Reproduce:**
  ```
  backend/.venv/Scripts/python.exe scripts/tfa4_failure_taxonomy.py baseten_g1 "G1/hybrid/v5/incident_only"
  ```

## 1. Funnel (G1, 106 ordinary test cases)

| Stage | Cases | Lost here |
|---|---|---|
| Gold target in packed context | 90 | 16 |
| Gold target in top 10 | 79 | 11 |
| Diagnosed file correct | 66 | 13 |
| Diagnosed symbol or key correct | 57 | 9 |
| Patch generated / applied | 68 / 68 | — |
| Reproducer passed | 53 | 15 |
| Visible suite passed | 53 | 0 |
| Hidden suite passed | 53 | 0 |
| Regression check failed | 0 | — |
| **Verified repair** | **51** | 2 |

Reading the funnel:

- **Retrieval is not the main bottleneck.** The gold code was delivered to the model in 90 of 106 cases.
- **The largest loss is at diagnosis.** Of the 90 cases with gold in context, 57 named the exact symbol or key.

The patch count (68) is higher than the correct-diagnosis count (57), and 6 cases verified with a diagnosis that was not exactly the gold target. This means patching is not limited to exact diagnoses.

## 2. Failure categories (earliest failing stage, one per case)

| Code | Category | G1 (55 failures) | G1+cfg (47) |
|---|---|---|---|
| C15a | Abstained: config key rejected by the grounding validator (key not in incident-only evidence) | **21** | 0 |
| C01 | Relevant code never retrieved | 6 | 5 |
| C07 | Correct diagnosis; patch failed the reproducer or visible tests | 5 | 3 |
| C12 | Patch rejected by the scope or test-literal safety policy | 4 | **10** |
| C04 | Root cause misidentified (off the dependency chain) | 4 | 6 |
| C05 | Symptom or intermediate step taken for the root cause (on the gold chain) | 4 | 0 |
| C06 | Cross-file dependency not followed (multi-file fault, only part diagnosed) | 3 | 4 |
| C15b | Abstained: no valid tool call or invalid arguments | 2 | 4 |
| C08 | Passed visible tests, failed hidden tests (overfitting) | 2 | 3 |
| C15c | Abstained: diagnosis tool budget exhausted | 2 | 1 |
| C09 | Patch did not apply | 1 | 1 |
| C02 | Correct file, wrong function or chunk | 1 | 1 |
| C15d | Output truncated at the token cap | 0 | 3 |
| unknown | Infrastructure (`sandbox_error`, `file_missing_or_binary`) or not assignable | 0 | 6 |

Three categories could not be assigned from the records, so they are reported as unknown rather than guessed:

- **C03 (insufficient context).** No per-case evidence shows that context size was the cause.
- **C11 (tests do not reproduce).** This is 0 by construction: every reproducer was verified to fail before the fix.
- **C13 (insufficient information in the case).** This overlaps C15a: in 35 of 53 config cases the gold key is absent from the incident text.

Strata (G1, verified/total):

| Stratum | Verified |
|---|---|
| Application code | 43/60 |
| Configuration | **8/46** |
| Multi-file | **1/13** |
| Distance 1 | 18/28 |
| Distance 2 | 21/45 |
| Distance 3 | 11/31 |
| Very hard | 1/11 |

Configuration faults by gold file type (G1):

| Gold file type | Verified |
|---|---|
| TOML only | 2/18 |
| Python settings | 6/21 |
| YAML | 0/4 |

## 3. Root causes, with evidence

1. **Config-key grounding (C15a, 21 cases).** `agent/handoff.py::validate_target` accepts a configuration key only if its bare name appears in an evidence item. Incidents describe symptoms and never name keys. The G1 traces hold 61 rejections of the form "config key X appears in no evidence item". This is a design choice that protects the controls, not a model error.
2. **Layered-configuration scope rule (C12, 4 cases in G1 and 10 in G1+cfg).** `repair/scope.py`, which is fingerprinted, accepts a config edit only if every changed line contains the key's environment-variable name, such as `billing_tax_rate`. Services with a pydantic `env_prefix` declare the key in TOML without the prefix (`tax_rate = "0.20"`), and table values (`[plans.team]` / `base_fee`) never repeat the key at all. Four G1+cfg cases edited the gold TOML declaration and were rejected: tfa4-087, -097, -103 and -104.
3. **TOML is not in the code graph.** `codeintel` parses Python, Compose and `.env` files only. A key whose effective value lives in `defaults.toml` has no graph node, so the graph walk cannot reach it. This matches the 2/18 rate for TOML-located faults.
4. **Multi-hop and multi-file reasoning (C04, C05, C06; 11 cases).** On the gold chain the model sometimes stops at the symptom or an intermediate step. In multi-file faults it diagnoses one location only, because the diagnosis schema holds a single target.
5. **Model output (C15b and C15d; 2 cases in G1, 7 in G1+cfg).** Malformed tool calls, and replies truncated at the 8,192-token patch cap.
6. **Infrastructure.** In G1+cfg, three cases ended in `sandbox_error`: tfa4-001, -002 and -042. They were not re-run, so G1+cfg (59/106) may be understated by up to three repairs.

## 4. Ranked improvement plan

| # | Change | Target | Component | Expected benefit | Cost | Risk | Verify by | Status |
|---|---|---|---|---|---|---|---|---|
| 1 | Layered-config scope rule (`TRACEFORGE_CONFIG_SCOPE=declared`) | C12 | `repair/config_scope.py` (new; outside the RC1 file set) | Up to 4 G1+cfg repairs (the gold-TOML rejections) | Small | Accepts slightly broader config edits. Code diagnoses are unchanged, and the rule is never stricter than the frozen one | Re-run G1+cfg pilot + test with `--config-scope declared` (≈ $0.55) | **Implemented, opt-in, 5 unit tests pass; not evaluated end to end** |
| 2 | Parse TOML config into codeintel nodes | C15a, C01, TOML stratum | `codeintel/config.py` | Graph reaches TOML-declared keys | Medium | Changes fingerprinted retrieval → new release candidate needed | Free offline replay of R@10, then a paid run | Not implemented |
| 3 | retrieved_config grounding with a control-protecting guard | C15a | `agent/config_grounding.py` | +8 repairs observed (51 → 59) without a guard | Small | Controls fell from 16/26 to 11/26. An evidence-anchor gate was predicted offline to give back about 4 repairs for 1–2 controls | Paid run | Trade-off documented; not default |
| 4 | Reminder or retry on a malformed tool call | C15b | `agent/diagnose.py` (fingerprinted) | ≤ 2–4 cases | Small | Changes RC1 | Paid run (responses are not cached) | Not implemented |
| 5 | Enable the facts cache in the live graph build | Latency only | `retrieval/sources.py` (fingerprinted) | About 0.2 s per investigation | Trivial | None functionally | Timing | Not implemented (gain too small) |

### Status of the implemented change

`config_scope` is wired into the evaluation runner, the batch script (`--config-scope`) and the product. The default (unset) path is byte-identical, and the RC1 fingerprint test still passes.

The end-to-end paid run was blocked by the session's permission classifier and has not been executed. No improvement in verified repairs is claimed. To run it:

```
cd backend && bash ../runs/tfa4_batch/stream.sh F "--workload pilot --condition G1 --grounding retrieved --config-scope declared" "--workload test --condition G1 --grounding retrieved --config-scope declared"
```

The run is labelled `_declscope` in the ledger, so the existing baselines stay untouched.
