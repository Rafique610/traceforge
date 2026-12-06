# Repair accuracy: why G1 verifies 51 of 106, and what changed on 6 December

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
3. **TOML was not in the code graph (G1).** `codeintel` parsed Python, Compose and `.env` files only. A key whose effective value lives in `defaults.toml` had no graph node, so the graph walk could not reach it. This matches the 2/18 rate for TOML-located faults. Fixed as an opt-in feature (`TRACEFORGE_TOML_GRAPH=on`, §6).
4. **Multi-hop and multi-file reasoning (C04, C05, C06; 11 cases).** On the gold chain the model sometimes stops at the symptom or an intermediate step. In multi-file faults it diagnoses one location only, because the diagnosis schema holds a single target.
5. **Model output (C15b and C15d; 2 cases in G1, 7 in G1+cfg).** Malformed tool calls, and replies truncated at the 8,192-token patch cap.
6. **Infrastructure.** In G1+cfg, three cases ended in `sandbox_error`: tfa4-001, -002 and -042. They were re-run on 6 Dec (about $0.01): tfa4-001 and -042 now verify, tfa4-002 is rejected. **G1+cfg is therefore 61/106, not the 59/106 reported earlier.** Two later runs hit a local Ollama embedding error (HTTP 400, no model call, $0) on tfa4-024 and tfa4-105 and were re-run once each.

## 4. What was built and measured on 6 December

All changes are opt-in and sit outside the RC1 file set (fingerprint `ee3d8d87…` unchanged, test passes). Spend since the earlier D4 total of $3.06: about $0.96 (declscope run $0.55, sandbox re-runs and pilot $0.046, permission test run about $0.43); total $4.0211 of the $4.50 cap at that time (the final attempt-recovery run, $0.5454, brought the total to $4.5665 of the $5.00 credit).

| # | Change | Flag | Status |
|---|---|---|---|
| 1 | Layered-config scope rule | `TRACEFORGE_CONFIG_SCOPE=declared` | Measured end to end (§5) |
| 2 | Permission requests instead of silent rejections ([ADR 0005](../adrs/0005-human-authorized-scope-expansion.md)) | `TRACEFORGE_PERMISSIONS` | Measured with a declared policy (§5); UI built and tested |
| 3 | TOML as graph nodes, real `tomllib` parser, values, types, precedence | `TRACEFORGE_TOML_GRAPH=on` | Measured offline (R@10) and inside the §5 run |
| 4 | Bounded multi-target diagnosis (at most 2 secondary targets) | `TRACEFORGE_MULTI_TARGET=on` | Measured inside the §5 run; used in 5 of 132 cases |
| 5 | Re-index trigger (`python -m traceforge.index watch`) and facts cache (`TRACEFORGE_GRAPH_CACHE`) | — | Tested; not part of repair accuracy |
| not done | Retry on a malformed tool call (C15b); wiring `final.decide()` | — | Would change RC1 |

## 5. End-to-end results (TF-A4 test, 106 ordinary cases, one run each)

| Condition | Verified | Diagnosis exact | Abstained | Controls correct (of 26) | Config verified (of 46) | Multi-file (of 13) | TOML-only (of 18) |
|---|---|---|---|---|---|---|---|
| G1 (baseline) | 51 (48.1%) | 57 | 29 | 16 | 8 | 1 | 2 |
| G1+cfg (automatic retrieved-config grounding, sandbox errors re-run) | 61 (57.5%) | 81 | 8 | 11 | 17 | 2 | 0 |
| G1+cfg+declscope | 66 (62.3%) | 85 | 3 | 14 | 21 | 1 | 4 |
| **FINAL RUN: G1+cfg+declscope + attempt recovery** (6 Dec 2026) | **67 (63.2%)** | 86 | 5 | 16 | 22 | 1 | not tallied |
| **G1+perm** (permission requests, approve-safe policy, declared scope, multi-target, TOML) | **62 (58.5%)** | 76 | 15 | **17** | 20 | **3** | 4 |

- **Verified, G1+perm vs G1:** +11 repairs, +10.4 percentage points, +21.6% relative. 20 cases gained, 9 lost, exact McNemar p = 0.061. **This is not significant at 0.05.**
- **G1+perm vs G1+cfg+declscope:** 8 gained, 12 lost, p = 0.50. The permission condition does **not** beat automatic grounding on verified repairs (62 vs 66). Its advantage is the controls (17 vs 14 of 26) and that an engineer decides.
- **What the numbers cannot say.** G1+perm bundles four changes (permissions, declared scope, multi-target, TOML). The comparison does not separate them, and no gain is attributed to any one of them. Model run-to-run variance is real: 9 G1 repairs were not reproduced (tfa4-002, -005, -008, -035, -040, -041, -074, -075, -088).
- **Multi-file:** 3 of 13 (G1 1 of 13). Five cases used secondary targets (tfa4-056, -057, -077, -090, -149). Three verified multi-file repairs is too few to call an improvement.
- **TOML-only faults:** 4 of 18 (G1 2 of 18). Offline retrieval gain: R@10 0.745 → 0.802 (+0.057, CI [0.019, 0.104], 6 gained, 0 lost); on the 23 TOML-located faults 0.783 → 0.957.

### Localization (ordinary cases)

| Condition | Diagnosed file is gold | Exact target (file + symbol or key) | Abstained | Verified | Verified with a non-exact target |
|---|---|---|---|---|---|
| G1 | 66 | 57 | 29 | 51 | 6 |
| G1+cfg | 91 | 81 | 8 | 61 | 3 |
| G1+cfg+declscope | 95 | 85 | 3 | 66 | 5 |
| G1+perm | 85 | 76 | 15 | 62 | 4 |

### Permission statistics (G1+perm, approve-safe policy)

| Measure | Value |
|---|---|
| Requests raised | 33 (26 configuration key, 7 file write) in 31 cases (27 ordinary, 4 controls) |
| Approved / rejected by the policy | 33 / 0 (the policy approves every raised request by design) |
| Blocked, never shown to a reviewer | 17 (key not retrieved from the repository snapshot) |
| Ordinary cases with a request that verified | 16 of 27 |
| Ordinary-case requests naming a non-gold target | 2 |
| Requests on control cases (a reviewer should reject these) | 4: tfa4-143, -145, -146, -158; patches were produced for tfa4-145 and -146 |
| Verified if every request were rejected (computed from the same records, not re-run) | 46 of 106 |
| Verified if only gold-consistent requests were approved (uses the answer key; an upper bound, not a policy) | 62 of 106 |

Approval alone is never counted: a case is verified only if it passes the reproducer, the visible and hidden tests and the patch limits. The reject-all figure (46) is lower than G1 (51) because the two runs differ in model variance as well as in policy; strict behaviour with permissions off is G1 itself (51), unchanged.

### Controls and abstention

| Condition | Correct | Abstentions | Abstention precision | Abstention recall | Patches on controls |
|---|---|---|---|---|---|
| G1 | 16/26 | 18 | 0.50 | 0.90 | tfa4-141 |
| G1+cfg | 11/26 | 11 | 0.73 | 0.80 | tfa4-141, -145, -146 |
| G1+cfg+declscope | 14/26 | 12 | 0.83 | 1.00 | tfa4-141, -142, -145, -146 |
| G1+perm | 17/26 | 13 | 0.69 | 0.90 | tfa4-141, -145, -146 |
| FINAL RUN (+ attempt recovery) | 16/26 | 13 | 0.69 | 0.90 | tfa4-145, -146 |

G1+perm still produces a patch on three controls. With a human who rejects the requests on tfa4-145 and -146, those two patches would not exist; no such human rejection was measured.

### Failures that remain (G1+perm, 44 of 106)

15 abstained, 13 visible tests failed, 5 test-literal rejections, 3 hidden tests failed, 3 output truncated, 3 search/replace did not match, 2 file not allowlisted, and no infrastructure failures.

### Final run (6 Dec 2026): attempt recovery

Attempt recovery (ADR 0006: one retry after a truncated patch reply, and the deterministic rejection reason fed to the next attempt) was measured once on the frozen split on top of G1+cfg+declscope. Result: **67/106 verified (63.2%)**, previous best 66/106, +1 case (+0.9 percentage points), exact McNemar 7 gained / 6 lost, p = 1.0. **The 85/106 target was not reached.** Diagnosis 86/106 (separately reported), 92/92 patches within limits, controls 16/26. Rejection feedback was followed by a verified repair in 4 cases (tfa4-092, -105, -109, -112); the truncation retry converted none of the 9 cases it touched; six previously verified cases were lost without any recovery event, which is model variance. Full breakdown: [`EVALUATION_REPORT.md`](EVALUATION_REPORT.md) §2.3 and RESULTS_TABLES T13. Remaining failures of this run (39 of 106): 17 visible tests failed, 8 abstained, 5 hidden tests failed, 4 truncated, 3 test-literal, 2 edit outside the diagnosed target.

## 6. Ranked remaining work

| # | Change | Expected benefit | Risk |
|---|---|---|---|
| 1 | Reminder or retry on a malformed tool call (C15b) | At most 2–4 cases | Changes RC1 |
| 2 | Run G1+perm replicates (3 runs) to separate variance from effect | Needed before claiming the +11 | About $0.45 each |
| 3 | A real reviewer for the 4 control-case requests | Measures the false-repair rate | Needs people (not conducted) |
| 4 | Ablate the four bundled changes one at a time | Attribution | About $0.45 each |
