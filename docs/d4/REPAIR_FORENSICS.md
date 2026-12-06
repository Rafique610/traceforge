# Why correct diagnoses do not become verified repairs: forensic report and engineering plan

Date: 6 Dec 2026. Status: the analysis in sections 1 to 4 was written before any change (no code changed, no model called, no frozen or historical result touched); section 5 records the implementation and the targeted evaluation that followed. Every count below is produced by `python scripts/tfa4_repair_forensics.py` (output: `results/a4_ledger/revised/repair_forensics.json`) from the saved final run (G1 + retrieved config + declared scope + attempt recovery: 67/106 verified, 86/106 correct diagnoses). Gold labels are used only to describe failures after the fact.

**Data limit that shapes the findings.** The run directories keep, per attempt, the rejection *reason codes*, the tested diffs, the visible-test feedback and the token counts, but **not the rejected model replies or the exact patch prompts** (only a SHA-256 of each prompt). Where a root cause below depends on text that was not saved, it is marked HYPOTHESIS and the first plan item makes it checkable at zero cost.

## 1. The gap in one table

86 correct diagnoses, 67 verified: 19 lost after a correct diagnosis, plus 20 lost with a wrong or missing diagnosis (39 unverified in total; 22 of them have a correct diagnosis, 17 do not).

| Category (earliest point of failure) | n | Case IDs |
|---|---|---|
| Visible tests still failed after the patch | 17 | 011 033 056 057 059 060 061 064 065 070 078 085 096 098 100 135 137 |
| Hidden tests failed (visible passed) | 5 | 039 058 063 071 093 |
| Rejected before any test, final | 5 | test_literal: 016 027 044; edit outside target: 002 012 |
| Output truncated, no patch | 4 | 014 062 091 101 |
| Abstained | 8 | 075 090 094 095 102 103 104 107 |

(IDs are `tfa4-NNN`.) Three structural facts cut across all rows:

* **S1. Retries almost never get tested.** In 24 cases the first patch was applied and failed the visible tests. Their 42 later attempts: 30 never reached the sandbox (18 SEARCH text not found, 9 edit outside the diagnosed target, 3 no reply) and only 12 were tested. Only 2 of the 24 ended verified. Overall 61 of 67 verified repairs were verified on attempt 1; retries added 6.
* **S2. The same request is sent twice.** In 20 cases two consecutive patch prompts have identical SHA-256 (only the cache index differs, and serving is at temperature 0), so the second request repeats the first outcome.
* **S3. One diagnosed target per run.** All 12 multi-file cases failed (0/12) and every one of their patches touches 1 file. The final run had multi-target diagnosis off.

## 2. Findings by requested area

### 2.1 Repair planning (area 1)

**What the code does.** Diagnosis ends in `submit_diagnosis` (cause class, one path + symbol or config key, rationale, evidence ids). `agent/patch.py::ask_patch` then makes **one** model call, no tools: the prompt holds the rationale, the verbatim text of at most two editable files (the diagnosed path, the paths of cited evidence, and files mentioning the diagnosed name) and the rendered evidence. There is no step that states required modifications, dependencies, or the expected post-repair behaviour, and nothing checks the patch against any of these before the sandbox.

**Evidence that this costs repairs** (all from saved records):

| Failure type | Cases | Evidence |
|---|---|---|
| Value guessed, not derived | 071, 039 | 071 changed `low_stock_level` from 30 to 10 and passed the visible test, then failed the hidden test, so 10 was a value that satisfied the visible assertion, not the intended one. 039 set `socket_timeout=BRPOP_TIMEOUT_S + 1` (previously 2) and also failed hidden. Both diagnoses were correct. The patch prompt never asks where the new value comes from |
| Fix placed on the wrong side of an interface | 135 | The patch reordered arguments at the call site in `quote.py`; the visible tests call `coupons.discount_pct` directly and fail with `TypeError ... coupons.py:34` in all 3 attempts (identical failing tests each time) |
| Two independent faults, one patch | 056-065 (multi-file) | Gold labels name a code fault and a separate configuration default in two files (for example tfa4-059: `make_client` uses the database host *and* the default broker port is off by one). One diagnosed target cannot express both |

**Attribution:** repair planning (and diagnosis schema for multi-fault). **Proposed general solution:** a structured repair plan, produced only when the first patch fails or the diagnosis names a value to change: `{root_cause, targets[ file, symbol ], causal_chain, required_changes[], dependencies (callers/consumers/overrides to keep consistent), value_provenance (where the new value comes from: file/line or "none"), expected_behaviour (tied to the failing assertions)}`. The patch call receives the plan; a plan whose `value_provenance` is "none" for a constant is the trigger for a permission request or an explicit "value unknown" note instead of a silent guess. **Risk:** one extra request on failing cases only (about $0.0005 each, nothing for the 61 first-try successes); plans can be wrong and anchor the patch (mitigation: the plan is advisory and the scope and test gates are unchanged); must not widen the 2-file/60-line limits.

### 2.2 Causal dependency analysis, multi-file and interacting faults (area 2)

* **Where tracing exists.** Retrieval uses typed call, import, configuration, Compose and test edges (graph-guided retrieval); the effective configuration is in the evidence; the declared-scope rule (`repair/config_scope.py`) allows edits to the layer that declares a key. **At repair time none of this is walked again:** the patch stage sees the diagnosed files only, not the callers or consumers of the symbol, nor the override chain of the key.
* **Multi-file.** 12 gold multi-file cases (gold lists two files): 0 verified in the final run. They split: 9 visible failed (056 057 059 060 061 064 065 135 137), 2 hidden failed (058 063), 1 truncated (062). The diagnosis names one of the two faulty files in 8 of 12; the second site is never targeted because (a) the diagnosis schema holds one target (multi-target was off), and (b) the scope check rejects any edit outside it (`edit_outside_diagnosed_target`: 057 059 060 064). The opt-in multi-target run verified two of these (056 and 057) in the earlier G1+perm run, which is direct evidence that the limit is structural.
* **Layered TOML configuration is the largest single cluster.** 23 ordinary cases have `billing/defaults.toml` in the gold files; 6 are verified in the final run (G1: 2, declared scope: 4, perm: 4). **17 of the 39 unverified cases (44%) are in this cluster** (060 061 062 063 065 090 091 093 094 095 096 098 100 101 102 103 104). In four of them (061 062 093 098) the diagnosis is wrong against the gold origin that includes `defaults.toml`; whether it names the consumer code instead of the value's origin cannot be confirmed without re-reading the saved diagnoses (planned, offline). The final run had the TOML graph off.
* **Attribution:** diagnosis (target model) and repair planning, with retrieval a secondary factor (the abstained cases show ranks 1 to 10, listed in 2.5). **Solution:** (i) opt-in multi-target diagnosis with a re-diagnosis trigger (section 2.3) instead of a fixed second target; (ii) a *config-origin trace* evidence block for configuration diagnoses: for the diagnosed key, list each layer that declares or overrides it (defaults file, settings default, compose environment), the effective value, and each consumer, built from the graph that already exists (no new retrieval); (iii) enable the TOML graph in the next opt-in condition. **Risk:** more context per configuration case (token cost), second-target edits raise the chance of unrelated edits (keep the 2-file and 60-line limits and the permission request for any file the evidence does not justify).

### 2.3 Verification-guided repair (area 3)

**The feedback itself is good.** For tfa4-135 the retry prompt carried the exact failing tests, the file and line (`coupons.py:34`) and the `TypeError`. The failure is in what the loop does with it:

1. **No re-diagnosis.** After a visible failure the loop only re-asks the patch stage with the same diagnosed target. In 135 the traceback points outside the diagnosed target and the model cannot act on it (the scope check pins edits to the diagnosed symbol).
2. **S1 and S2.** 71% of the retries never reach the sandbox; the retry prompt is also internally contradictory: it says "your previous edit was applied" but the `<source_file>` blocks show the **base** revision, and `run_repair` applies every attempt to the base (`read_base_file(repo_path, base_sha, p)`), not cumulatively. A model that builds on its previous edit writes SEARCH text that exists only in the edited file and gets `no_match`. HYPOTHESIS (the rejected replies were not saved), supported by: in all 8 single-file visible-failed cases (011 033 070 078 085 096 098 100) at least one retry was rejected before testing, and in 6 of them both retries were; overall 18 `no_match` rejections against 12 tested retries.
3. **Passing visible tests after a retry does not imply a correct fix.** 058 063 093 passed visible on attempt 2 or 3 and failed hidden: the retry optimises for the visible assertion.
* **Attribution:** execution/verification loop design. **Solution:** (a) make the prompt truthful: "your previous edit was NOT kept; edit the base file shown"; (b) when a retry is rejected before testing, give the next request the deterministic rejection text *in addition to* the visible feedback; (c) never send an identical request twice (if the prompt hash repeats, add the last rejection and the tested-failure summary); (d) after a tested failure, if the failing traceback names a file or symbol outside the diagnosed target, raise a bounded secondary-target request through the existing permission flow (2 files max) rather than editing silently. **Risk:** longer retry prompts; secondary targets may let a wrong guess edit more code (limits and approval unchanged).

### 2.4 Patch generation (area 4)

| Problem | Cases | Root cause and evidence | Attribution | General solution | Risk |
|---|---|---|---|---|---|
| Incorrect target | 002 011 058 078 085 093 098 135 | Diagnosis names a nearby but wrong symbol or file (002 is a graph-misleads case: the diagnosed target is not the gold file `queue.py` and all three attempts were rejected as outside the diagnosed target) | Diagnosis | Planning step with causal chain; re-diagnosis on repeated failure | Extra requests |
| `test_literal` false positives | 016 027 044 | Gold repairs reintroduce a domain constant that also occurs in the tests: a status string (`cancelled`, `confirmed`), an HTTP code (`200`). Rule D31 flags any added literal found in the visible tests in a comparison/return position, three attempts each, identical reason every time | Verification policy | Exempt a literal that already occurs in the **non-test source of the same service** (domain vocabulary); keep rejecting literals that appear only in the tests | Weaker guard against copied expectations; hidden tests remain the real guard. Needs a unit test with a synthetic copy-the-test patch that must still be rejected |
| Edit scope too narrow for imports | 012 | Fix needs `ROUND_HALF_UP`; the changed line is the module import (`money.py:3`), rejected because only import *insertions* are exempt | Verification policy | Allow modifying an import line when the imported name is used inside the diagnosed symbol | Slightly larger edit surface inside the same file |
| Output truncation | 014 062 091 101 | **Only retries truncate.** Reply sizes per request were 31 to 1,255 tokens, then 8,192 (the cap), then 12,288 (recovery retry), and the case ends with no patch (saved token counts for 014, 062, 091, 101). The larger cap did not help in any of the four; the extra tokens look like unplanned deliberation, not a too-small cap (HYPOTHESIS, replies not saved) | Patch generation | Plan-on-failure (2.1) so the retry starts from a plan; cap deliberation with a short answer-only instruction on the first retry rather than after exhaustion | Plans consume tokens |
| Schema validation | 075 | `submit_diagnosis` rejected three times (`invalid_output`); raw arguments not saved | Diagnosis contract | Return the validator's message to the model (typed correction) and persist the arguments | Small |
| Patch limits | none | All 238 saved diffs (all attempts, all cases) change at most 10 lines in 1 file; no failure in this run is a limit rejection. Limits are not the cause | n/a | Keep | n/a |

### 2.5 Abstention (area 5)

All 8 abstentions are configuration or TOML cases. **None was caused by a confidence threshold; do not lower any.**

| Cases | Reason code | Justified? | Root cause and evidence |
|---|---|---|---|
| 090 103 104 | `unsupported_target: symbol not found` | **No** | The diagnosis was correct (right file `defaults.toml`, right key) but named a path *and* a config key with no symbol. `agent/handoff.py::validate_target` takes the `if diag.path:` branch first and requires `read_symbol(path, "")`, which is `None` for a TOML file. Diagnosis shape vs outcome over all 106 cases: path+key without symbol **0 verified of 3**; key only 19 of 30; path+symbol 46 of 66. A deterministic validator defect, not model quality. 090 and 104 verified in other conditions |
| 094 102 | `model_output_malformed` | **No** | Both end with two consecutive diagnose replies of exactly 4,096 tokens: the diagnose output cap was exhausted by reasoning, so no valid tool call arrived. The model had already read the right file for part of the run (gold rank 10) |
| 075 107 | `invalid_output`, `model_output_malformed` | 075 **No** (mechanical, gold rank 4); 107 **mostly justified** (gold file not retrieved) | No valid `submit_diagnosis` after 3 and 8 requests. The retry-on-malformed-call item (C15b) was left undone in the earlier analysis because it changes RC1 |
| 095 | `insufficient_evidence` | **Yes** | The gold origin is not retrieved (rank 13); `sufficient_evidence=false`. A retrieval miss, correctly refused |

**Attribution:** diagnosis-to-handoff validator (3), diagnose output budget (2), output contract (2), retrieval (2: 095 and 107). **Solution:** fix `validate_target` so a config diagnosis is validated against the key in the named file (not as code); one bounded corrective retry after a malformed or capped diagnose reply that returns the validator message; leave the evidence-sufficiency and grounding rules untouched. **Risk:** the validator fix lets more config diagnoses reach the patch stage (more attempts, a few more wrong patches, still gated by tests and approval); the retry adds at most one request per malformed case.

### 2.6 Attempt recovery (area 6)

Recovery fired in 19 ordinary cases (25 events) and 4 verified (092 105 109 112), all in cases whose **first attempt was rejected before testing**:

| First attempt | Cases with recovery | Verified |
|---|---|---|
| rejected `no_match` | 5 | 3 |
| rejected `edit_outside_diagnosed_target` | 3 | 1 |
| rejected `test_literal` | 3 | 0 |
| applied and failed visible tests (truncation retry only) | 8 | 0 |

**Why no attributable gain.** (1) It only helps where the first attempt is rejected (3 of 5 and 1 of 3 converted), while the large failure population is *tested then failed* (24 cases): `rejection_feedback` is applied only when `feedback is None`, so once visible-test feedback exists, a later rejected attempt gets **no** rejection reason and the next prompt repeats (S1, S2). (2) Its truncation retry converted 0 of 9: those truncations are deliberation on a hard retry, which a larger budget does not fix. (3) It cannot address wrong targets, multi-file faults, `test_literal` false positives (the model is told the reason three times and the rule still blocks the correct fix), constant guessing, or validator abstentions. (4) Several cases verified in another condition are lost here (002 011 012 033 056 057 070 075 078 090 104 107): 090 and 104 are the validator defect above (diagnosis shape decides the outcome); the others look like first-attempt variation (not provable without the missing prompts). The +4 from recovery is therefore real but small, and it is offset by cases verified in other conditions and lost here without any recovery event, which a single run cannot separate from variation.

## 3. Prioritized implementation plan

All items touch fingerprinted RC1 files (`handoff.py`, `patch.py`, `loop.py`, `policy.py`, `scope.py`, `repair_run.py`), so each is an opt-in wrapper in new modules under a new condition label and a new fingerprint, as `attempt_recovery.py` was; the frozen RC1 files and all historical results stay unchanged. Retrieval, permission requests, approval, hidden-test isolation, control handling and the 60-line/2-file/no-test-edit limits are not touched. No case IDs or gold values are used anywhere.

| # | Change | Pool (cases) | Offline-testable (no API) | Risk |
|---|---|---|---|---|
| 0 | Persist per attempt: the prompt text (hash plus body), the raw reply, the rejection detail (nearest real lines, matched count), and malformed tool-call arguments. Zero model cost | enables 1-9 | yes | storage only; prompts contain no hidden-test data |
| 1 | `validate_target`: validate a config diagnosis by key presence in the named file, not as a code symbol | 090 103 104 | yes: unit tests over the three saved diagnoses and synthetic shapes | more config diagnoses reach patching |
| 2 | Retry loop: truthful prompt (base file, previous edit not kept); rejection text added to visible feedback; never resend an identical prompt | 16 (S1, S2) | partly: prompt builder and de-duplication by unit tests; effect needs a live subset | longer prompts |
| 3 | D31 literal rule: exempt literals present in the service's non-test source | 016 027 044 | yes: synthetic copy-the-test patches must still be rejected | weaker copy guard |
| 4 | Scope: allow editing an import line whose name the diagnosed symbol uses | 012 (002) | yes | small |
| 5 | Diagnose stage: one corrective retry after a malformed or capped reply, returning the validator message; persist the arguments | 075 094 102 107 | yes with a fake chat function | one extra request per malformed case |
| 6 | Plan-on-failure: structured repair plan with value provenance, only after a failed first patch; unknown-provenance constants trigger a permission request | 039 071 + retry pool | prompt/schema tests only | tokens on failing cases; plan can anchor errors |
| 7 | Re-diagnosis trigger: failing traceback outside the diagnosed target raises a bounded secondary-target request (existing permission flow); extend multi-target | multi-file 9 | scope and request logic by unit tests | edits to a second file, limits unchanged |
| 8 | Config-origin trace evidence block and TOML graph on for configuration diagnoses | billing TOML 17 | graph/evidence output on saved cases | more context tokens |

**What the plan can honestly promise.** The pools above are the cases a change *could* affect, not a forecast. Items 1, 3, 4 and 5 are deterministic and checkable offline. Items 2, 6, 7 and 8 change model inputs and can only be confirmed by running the affected cases. Run-to-run variation is real (12 of the 39 unverified cases were verified in another condition, 12 cases verified elsewhere were lost this run), so a single run cannot separate a gain of a few cases from noise.

**Cost of confirming.** Budget left: $0.4335. The final run cost $0.5454 for 132 cases (about $0.004 per case). Re-running only the roughly 40 affected cases once would cost about $0.17; a second pass about the same. This needs your explicit go-ahead; nothing is run now.

## 4. Constraints check

| Constraint | Status |
|---|---|
| Architecture (semantic anchors, hierarchical and graph-guided retrieval, evidence ranking) | untouched |
| 60 lines, 2 files, no test edits | untouched; the 238 saved diffs are at most 10 changed lines, 1 file |
| Permission requests and approval | reused for secondary targets and unknown values; not weakened |
| Case IDs / expected answers in code | none; IDs appear only in this report as evidence |
| Frozen data and historical results | untouched (new files only: this report, `scripts/tfa4_repair_forensics.py`, `results/a4_ledger/revised/repair_forensics.json`) |
| Hidden-test isolation, control handling | untouched |
| API calls, benchmark | none |

## 5. Implementation and targeted evaluation (added after the analysis, 6 Dec 2026)

**Implemented** (opt-in, `backend/traceforge/agent/repair_v2.py`, flag `TRACEFORGE_REPAIR_V2=on`, batch flag `--repair-v2`; RC1 fingerprint ee3d8d87... unchanged, RC2 has its own fingerprint recorded in `run_meta.json`): plan items 0 to 8 as one module, with the mapping: (0) prompts and raw replies persisted per attempt (`prompts.jsonl`, `repair_v2.json`); (1) config-target validator; (2) truthful retry loop with attempt history and no identical request; (3) D31 domain-vocabulary literals; (4) import-line scope; (5) one corrective diagnose retry; (6) plan-on-failure with value source (a value with no source is flagged for review, never auto-approved); (7) secondary-target candidate through the existing permission workflow (`file_write` request, 2-file limit kept); (8) configuration-origin block in the patch prompt, with the TOML graph enabled in the evaluation condition. Not implemented as designed: a value with no stated source does not raise a permission request, it is only flagged in `repair_v2.json` (the product's review UI has no request kind for it, and none fired in the evaluation).

**Tests (offline, no model):** `backend/tests/agent/test_repair_v2.py` (25 unit tests) and `test_repair_v2_e2e.py` (scripted end-to-end run: malformed diagnosis, corrective retry, failed first attempt, plan, truthful second prompt, persisted prompts), plus the affected suites (agent, repair, evaluation: 616 passed).

**Measured** (one run per case, targeted subset, `results/a4_ledger/revised/rc2_targeted.json`, `scripts/tfa4_rc2_report.py`):

| Subset | Cases | Before (final run) | After (RC2) |
|---|---|---|---|
| Ordinary cases unverified in the final run | 39 | 0 verified | **21 verified** (13 never verified before, 8 verified in an earlier condition) |
| Previously verified sample (regression check) | 24 | 24 | **23** (tfa4-105 lost, `no_match`) |
| Controls (evenly spaced subset) | 17 | 11 correct | **12 correct** (3 gained, 2 lost) |

Per forensic category, what happened to the 39 phase-A cases (exact, from the saved records): of the 8 abstentions, 6 now verify (075 090 102 103 104 107), 094 reaches the patch stage and truncates, 095 patches and fails the hidden suite; of the 5 rejected before any test, 2 verify (012 after the import-line fix, 027 after the domain-literal fix), 016 now passes the literal check but fails the hidden suite, 002 now fails the visible tests and 044 is still rejected for a test literal; of the 4 output-truncated, 014 and 101 verify, 062 truncates again and 091 now fails the visible tests; of the 12 multi-file cases, 4 verify (059 060 135 137); the 18 still unverified are 6 output-truncated at the patch stage (056 057 062 065 094 100, now the largest group), 5 visible tests failed (002 011 061 064 091), 6 hidden tests failed (016 039 058 063 071 095) and 1 test literal (044). The guessed-constant cases (039, 071) are unchanged because their first patch passed the visible tests, so no plan or value-source step followed.

**Interpretation limits (unchanged by the result):** the 39 were selected on failure (about 7 expected to verify on any re-run); changes were run together with the TOML graph and the approve-safe policy and not ablated; no full-benchmark RC2 number exists; the projection (about 78 to 85 of 106, range 74 to 88) is a projection. Controls: two regressed (141, 162, "wrong control diagnosis"), so unchanged control handling is not demonstrated beyond this 17-case subset. Hidden-test isolation: 0 fragment hits in 80 runs. Patch limits: in the 80 RC2 runs every saved diff has at most 14 changed lines and at most 2 files, and none edits a test file. Credit: RC2 used $0.386 (ledger) of the remaining $0.4335; $0.048 left.

**Next (not done, no credit left):** a full-benchmark RC2 run with replicates; ablation of the nine fixes; the patch-stage truncation (plan-then-edit in two requests, or a hard answer-only instruction on the first retry).

**Update (7 Dec 2026): full-split run.** The remaining 52 cases were later run with the second Baseten key. Across all 106 ordinary cases RC2 verified 85 (final run: 67; 21 gained, 3 lost). The limits above still apply: one run per case, fixes designed from these same cases (not held out), no ablation. See `docs/d4/EVALUATION_REPORT.md` section 2.5.
