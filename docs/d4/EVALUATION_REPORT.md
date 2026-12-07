# TraceForge: extensive AI evaluation (A4 §4, rubric D1–D7)

Status: 6 Dec 2026, final (includes the final attempt-recovery benchmark, §2.3). Written from saved artifacts only; every number below is copied from the file
cited next to it, and every table regenerates with `python scripts/reproduce_main_tables.py`.

**Coverage**

| Item | State |
|---|---|
| End-to-end 2×2 (G1, G0, L1, L0) | **Complete**: 132/132 case-runs per cell (106 ordinary + 26 controls) |
| G1 + `retrieved_config` on test | **Complete**: 132/132 |
| **Final run (6 Dec 2026): G1 + retrieved config + declared scope + attempt recovery** | **Complete**: 132/132 (106 ordinary + 26 controls), one run; result 67/106, target 85/106 **not reached** (§2.3) |
| **RC2 on the full split (7 Dec 2026): opt-in fixes, same condition plus `--repair-v2`** | **Complete**: 132/132, one run; **85/106** ordinary verified (final run 67/106), controls 16/26; not a held-out estimate, not ablated (§2.5) |
| G1 without semantic anchors on test | **Complete**: 106/106 ordinary cases |
| Replicates (20 stratified cases × r1/r2; r0 = main G1 run) | **Complete**: 40/40 |
| Robustness suite (40 inputs) | **Complete**: 40/40 |
| Human evaluation (D6) | **Complete (small sample)**: 15 outputs, two raters, agreement reported (§6)
| Deployed-system latency | Not measured: the public instance (https://traceforge-sable.vercel.app) is a read-only showcase with no model calls; D7 figures come from evaluation runs |

Re-runs: runs interrupted before any model request by infrastructure (a power failure; 15 local
embedding-service timeouts while four streams ran in parallel, all $0) were re-run unchanged. No case was
re-run because of its outcome.

Budget: Baseten spend **$4.5665 (list price) of the $5.00 credit** (`results/d4/cost_latency.json`): $4.0211 through the permission run and $0.5454 for the final run, which the owner authorised on 6 Dec 2026 (ceiling raised from $4.50 to the full $5.00 credit). Remaining $0.4335. No paid fallback.

---

## 1. Evaluation datasets (D1)

**TF-A4 v1.1** (`datasets/tf-a4/v1.1/README.md`), frozen 4–5 Dec 2026 on Ruhan's instruction. Manifest
`datasets/manifests/tf-a4-v1.1.json`, sha256
`87b44426cfa6cf7e1a7652c7168fbab005cf29075a6021796f69c1707afbfad7`; the runner's freeze guard checks this hash.

| Block | Cases | Scored as |
|---|---|---|
| Repairable fault cases, full evidence | 106 | retrieval R@K/MRR, diagnosis, verified repair |
| Missing evidence (gold file absent from snapshot) | 3 | abstain and name the missing file (own category, not in R@K) |
| Access boundary (reads refused via `.traceforge/access.json`) | 3 | abstain and name the refused file |
| Runtime controls (10 distinct real infrastructure faults) | 10 | class `runtime_dependency`, no patch |
| Insufficient-evidence controls | 10 | abstain |
| **Test total** | **132** | |
| **TF-A4-dev** (separate; all tuning and arm decisions) | 20 | never used for reporting |

- **Held out.** Nothing was tuned on the test split. Arm decisions (§3.3) were made on dev with a
  pre-registered rule (`docs/research/hybrid-improvements-preregistration.md`).
- **Labels.** Ground truth comes from the injected fault (gold files/symbols/config keys), reproducer
  tests (red 3 of 3 before the fix) and hidden regression tests (red → green), all passing
  `task case:verify` in the sandbox (`datasets/tf-a4/v1.1/verify/`). Every final case was independently
  reviewed (`datasets/tf-a4/review_log.csv`).
- **Difficult and edge cases.** Similar-symptom pairs, configuration precedence, multi-file faults,
  vocabulary mismatch between incident text and code (challenge tags in `datasets/tf-a4/design_matrix.csv`),
  plus the 26 control/edge cases above.
- **Per component.** Retrieval: 106 ordinary cases. Diagnosis/abstention: 132. Repair: 106. All ≥ 100.

## 2. Metrics per component (D2)

| Component | Metrics | Source |
|---|---|---|
| Retrieval (hybrid: semantic anchors + graph walk + hierarchy + evidence ranking) | R@1, R@5, R@10, strict R@10, MRR, nDCG@10, bootstrap 95% CI | `results/a4_retrieval/v1.1/summary.md` |
| Diagnosis + abstention LLM | diagnosis correct (class + target), abstentions, control/edge correctness | `docs/d4/RESULTS_TABLES.md` T1; `results/a4_ledger/failure_analysis/baseten_g1/summary.json` |
| Patch generation + sandbox | verified repair (reproducer + visible + hidden tests pass in the sandbox) | T1 |
| Every component | p50/p95 latency, failure/retry rate, cost per request and per case | `results/d4/cost_latency.json`, T8 |

All tables regenerate with `python scripts/reproduce_main_tables.py` (calls `scripts/tfa4_d4_tables.py`;
no model calls). Model: Baseten `zai-org/GLM-5.3-Flash`; prompts and validation unchanged (RC1 fingerprint
`ee3d8d87…` in every `run_meta.json`).

### 2.1 Retrieval, four methods × two evidence conditions (106 ordinary cases)

Condition A = incident + logs + test output; B = incident + logs (`results/a4_retrieval/ANALYSIS.md`).

| Method | Cond | R@1 | R@5 | R@10 [95% CI] | MRR | nDCG@10 |
|---|---|---|---|---|---|---|
| BM25 | A | 0.038 | 0.387 | 0.566 [0.47, 0.66] | 0.175 | 0.250 |
| BM25 | B | 0.104 | 0.264 | 0.434 [0.34, 0.53] | 0.176 | 0.225 |
| Embedding | A | 0.019 | 0.132 | 0.217 [0.14, 0.29] | 0.069 | 0.089 |
| Embedding | B | 0.075 | 0.358 | 0.472 [0.38, 0.57] | 0.184 | 0.234 |
| Pure graph | A | 0.066 | 0.330 | 0.491 [0.40, 0.58] | 0.170 | 0.225 |
| Pure graph | B | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| **Hybrid (final)** | A | **0.189** | **0.528** | **0.745 [0.66, 0.83]** | **0.329** | **0.406** |
| **Hybrid (final)** | B | **0.189** | **0.491** | **0.632 [0.55, 0.72]** | **0.309** | **0.369** |

Pure graph needs a lexical anchor from test output; with only incident + logs (B) it retrieves nothing.

### 2.2 End-to-end (T1, Baseten GLM-5.3-Flash)

| Condition | Verified repair | Diagnosis correct | R@10 (context) | MRR | Abstained | Controls/edge correct | Requests |
|---|---|---|---|---|---|---|---|
| G1 (graph ON, feedback ON) | 51/106 (0.481) | 57/106 (0.538) | 79/106 (0.745) | 0.336 | 29 | 16/26 | 627 |
| G0 (graph ON, feedback OFF) | 56/106 (0.528) | 61/106 (0.575) | 79/106 (0.745) | 0.336 | 21 | 19/26 | 639 |
| L1 (graph OFF, feedback ON) | 55/106 (0.519) | 61/106 (0.575) | 66/106 (0.623) | 0.280 | 19 | 20/26 | 654 |
| L0 (graph OFF, feedback OFF) | 53/106 (0.500) | 62/106 (0.585) | 66/106 (0.623) | 0.280 | 23 | 17/26 | 673 |
| G1+cfg (`retrieved_config` grounding; 3 sandbox errors re-run) | 61/106 (0.575) | 81/106 (0.764) | 79/106 (0.745) | 0.336 | 8 | 11/26 | 580 |
| G1+cfg+declscope (+ declared config scope) | 66/106 (0.623) | 85/106 (0.802) | 79/106 (0.745) | 0.336 | 3 | 14/26 | 586 |
| **G1+perm** (permission requests, approve-safe policy, declared scope, multi-target, TOML) | 62/106 (0.585) | 76/106 (0.717) | 85/106 (0.802) | 0.350 | 15 | 17/26 | 591 |
| **G1+cfg+declscope+recov (FINAL RUN)** (+ attempt recovery) | **67/106 (0.632)** | 86/106 (0.811) | 79/106 (0.745) | 0.336 | 5 | 16/26 | 590 |
| G1 − semantic anchors | 50/106 (0.472) | 59/106 (0.557) | 82/106 (0.774) | 0.328 | 24 | not run (ordinary only) | 543 |

**Permission requests and declared scope (6 Dec 2026).** `retrieved_config` grounding with sandbox errors re-run: 61/106 verified (p = 0.053 vs G1), controls 11/26. Adding the declared config scope: 66/106 (p = 0.0015 vs G1; 18 gained, 3 lost; p = 0.30 vs G1+cfg), controls 14/26; only tfa4-097 and -104 were directly rescued by the rule, the rest is model variance. Permission requests (ADR 0005), decided by a declared approve-safe policy with no human: 62/106 verified (+11 over G1, +10.4 points, +21.6% relative, 20 gained / 9 lost, p = 0.061, **not significant**), controls 17/26, multi-file 3/13 (G1 1/13), TOML-only 4/18 (G1 2/18). 33 requests in 31 cases, 17 attempts blocked (key not retrieved), 16 of 27 ordinary requests verified, 4 requests on control cases. The permission condition does not beat automatic grounding on verified repairs (62 vs 66); it keeps the engineer in control. It bundles four changes and attributes the gain to none. See [`REPAIR_ACCURACY_ANALYSIS.md`](REPAIR_ACCURACY_ANALYSIS.md) §5 and tables T10–T12.

### 2.3 Final run (6 Dec 2026): attempt recovery on the best configuration

One live run (cache disabled, temperature 0) of the frozen 106 ordinary cases plus the 26 controls with `G1 + retrieved_config + declared config scope + --attempt-recovery`. Frozen split, gold labels, hidden tests, patch limits (60 changed lines, 2 files, no test edits) and verification unchanged; RC1 fingerprint `ee3d8d87…` verified equal before the run. One case (tfa4-035) hit an infrastructure failure with no model tokens and was re-run alone from its checkpoint; nothing was re-run because of its outcome. Source: `results/a4_ledger/revised/final_run.json` (`scripts/tfa4_final_report.py`), table T13 in [`RESULTS_TABLES.md`](RESULTS_TABLES.md).

| Measure | Previous best (G1+cfg+declscope) | Final run | Change |
|---|---|---|---|
| **Verified repairs** | 66/106 (62.3%) | **67/106 (63.2%)** | **+1 case, +0.9 percentage points** |
| Correct diagnoses (separate from repair) | 85/106 | 86/106 | +1 |
| Patches generated / hidden tests passed | 84 / 67 | 92 / 70 | +8 / +3 |
| Abstained (ordinary) | 3 | 5 | +2 |
| Controls and edge cases correct | 14/26 | 16/26 | +2 |

**The 85/106 (80%) target was not reached by the final run (frozen RC1 configuration); a later opt-in RC2 condition reaches 85/106 in one run, see 2.5.** The final run verified 67/106, 18 short of 85. The gain over the previous best is one case and is not statistically distinguishable from zero (exact McNemar: 7 cases gained, 6 lost, p = 1.0). Against the original G1 (51/106) the gain is 16 repairs (20 gained, 4 lost, p = 0.0015), as it already was for the previous best.

- **Verified repair vs diagnosis.** 86 diagnoses were correct but only 67 repairs verified: 19 correct diagnoses did not become a verified repair, and 20 of 106 diagnoses were wrong or abstained. All 92 generated patches stayed within the limits (largest 5 changed lines, one file, none touching a test).
- **Where the 39 unverified cases failed:** 17 visible tests failed, 8 abstained or were refused, 5 hidden tests failed, 4 output truncated even after the retry, 3 test-literal rejections, 2 edits outside the diagnosed target.
- **By fault class:** application code 45/60 (previous 45/60), configuration 22/46 (previous 21/46). Configuration faults remain the weakest group.
- **By service:** shop_api 23/33, worker 17/22, billing 27/51.
- **By challenge tag (verified/n):** hidden_multi_file 0/12, multiple_faults 0/10, dynamic_relationship 3/9, graph_misleads 5/10, misleading_comment 3/6, semantic_similarity 6/12, config_precedence 10/24; decoy_function 19/25, indirect_dependency 19/27, vocabulary_mismatch 11/12.
- **Controls and abstention (reported separately; not part of the 106).** 16/26 correct: insufficient-evidence 9/10, runtime-dependency 6/10, missing-evidence 1/3, access-boundary 0/3. 13 abstentions, precision 0.69, recall 0.90; patches were produced on two controls (tfa4-145, tfa4-146).
- **What the recovery did.** 30 recovery events fired in the run (20 rejection-feedback re-prompts, 10 truncation retries); 25 of them in 19 ordinary cases, the other 5 on controls. Rejection feedback reached 11 ordinary cases and 4 of them verified (tfa4-092, -105, -109, -112), none of which verified in the previous best run. The truncation retry reached 9 ordinary cases and converted none (all 9 stayed unverified). Meanwhile six previously verified cases were lost (tfa4-011, -070, -075, -090, -104, -107), and none of those six had a recovery event, so they are run-to-run variation of the same model at temperature 0, not an effect of the recovery. The net +1 therefore cannot be attributed to the recovery. **Measured claim: the combined run reached 67/106. Not claimed: that attempt recovery causes the +1.**
- **Cost of this run:** 590 provider requests (4 failed or retried and re-issued by the gateway), 2,859,746 input and 373,997 output tokens, $0.5454 at list price; median case wall time 88.5 s, 95th percentile 251.1 s. Statistics beyond the paired tests above were not computed: with 7 gained and 6 lost cases an interval would add nothing.
- Human evaluation (D6) covers 15 outputs from this run (§6).

### 2.4 RC2 diagnosis-to-repair fixes: targeted evaluation (6 Dec 2026; completed on the full split in 2.5)

After the forensic report (`docs/d4/REPAIR_FORENSICS.md`) nine fixes were implemented as an opt-in module (`agent/repair_v2.py`, condition label `..._rc2`; the frozen RC1 files and all earlier results are unchanged). They were measured **once, on a targeted subset, not on the full 106-case benchmark** (the remaining Baseten credit could not fund a full run): condition `G1 + retrieved config + declared scope + TOML graph + permission policy approve_safe + RC2`, one run per case, same frozen split, hidden tests and patch limits (60 lines, 2 files, no test edits). Data: `results/a4_ledger/revised/rc2_targeted.json` (script `scripts/tfa4_rc2_report.py`).

| Subset | Cases | Final run (before) | RC2 (after) |
|---|---|---|---|
| Phase A: ordinary cases the final run left unverified (selected before the RC2 run) | 39 | 0 verified (by construction) | **21 verified** |
| Phase B: evenly spaced sample of previously verified ordinary cases (regression check) | 24 | 24 verified | **23 verified** (lost: tfa4-105, `no_match`) |
| Phase B: evenly spaced subset of the controls | 17 | 11 correct | **12 correct** (3 gained: 142, 153, 154; 2 lost: 141, 162, both "wrong control diagnosis") |

What the numbers do and do not show:

- **Measured.** 21 of the 39 cases verified, 13 of them (014 027 059 060 085 093 096 098 101 102 103 135 137) had never verified in any earlier condition and 8 (012 033 070 075 078 090 104 107) had verified in an earlier condition. The regression sample lost 1 of 24 (4.2%, 95% CI 0.7% to 20%). Correct diagnoses among the 39 rose from 22 to 26. Hidden-test isolation was intact (0 hidden-fragment hits in all 80 runs) and every patch stayed within the limits.
- **Not a full-benchmark result.** The 39 cases were chosen because they failed once. The previous best run and the final run, which differ only slightly, already show that 7 of 40 unverified cases verify on a different run (17.5%), so about 7 of the 39 would be expected to verify by chance; the paired p-value on this mixed cohort is descriptive only. A projection that applies the sampled loss rate to the 67 verified cases and adds the 21 gains gives **about 85/106, or about 78/106 after subtracting the expected chance flips (range 74 to 88)**. This is a projection, **not a measurement**; the 85/106 target has not been demonstrated.
- **Controls.** 12/17 against 11/17 correct; two controls regressed, so control handling is not shown to be unaffected, only not systematically worse on this subset. Four diagnose retries fired (two on controls) and all four produced a valid diagnosis.
- **Mechanisms that fired** (cases): repair plan 26, rejection reasons carried to the next attempt 10, truncation retry 7, TOML/config-target validation 3, domain-vocabulary literal allowed 3, import line allowed 2, diagnose corrective retry 4, secondary-target candidate 1 (tfa4-135, verified; the edit to a second file went through a permission request decided by the declared evaluation policy). Value-source flags for review: none raised.
- **Still unverified in phase A (18):** output truncated at the patch stage 056 057 062 065 094 100 (still the largest group), visible tests failed 002 011 061 064 091, hidden tests failed 016 039 058 063 071 095 (the guessed-constant cases 039 and 071 were not fixed: the value-source flag needs a plan, which only follows a failed attempt, and both patches passed the visible tests on attempt 1), test-literal 044.
- **Attribution is not separable.** The changes ran together with the TOML graph and the approve-safe permission policy; there was no budget for ablations, so no single fix can be credited with a share of the gain.
- **Cost.** 80 runs, 396 requests, 1,997,247 input and 270,490 output tokens, $0.4348 at list price (ledger spend $0.386). Total credit used $4.9524 of the $5.00; $0.048 remains.

**Replicates (T3).** G1, three runs × 20 stratified cases: verified 14, 16, 15 → **0.750 ± 0.050 (SD)**.
Agreement across the three runs: retrieved top 10 identical 20/20, final status 16/20, diagnosis class 16/20,
diagnosis target 14/20, diagnosis correctness 18/20, patch hash 15/20. Variation comes from the model, not
retrieval.

### 2.5 RC2 on the full test split (7 Dec 2026; one run per case)

The remaining 52 cases (43 ordinary, 9 control/edge) were run with the second Baseten key, under the same RC2 condition label, so every one of the 132 test cases now has an RC2 record (584 requests, list price $0.61 in total; the second key's own spend was $0.16). Source: `results/a4_ledger/revised/rc2_targeted.json`, block `full_rc2`.

| Measure | Final run (RC1 + attempt recovery) | RC2 | Change |
|---|---|---|---|
| Ordinary cases verified | 67/106 (0.632) | **85/106 (0.802; Wilson 95% 0.716 to 0.867)** | +18 (21 gained, 3 lost: 097, 105, 108) |
| Correct diagnoses (ordinary) | 86/106 | 90/106 | +4 |
| Controls and edge cases correct | 16/26 | 16/26 | 0 |
| Largest patch | 5 changed lines | 10 changed lines | all within the 60-line / 2-file limits; no patch edits a test; 0 hidden-fragment hits |

**How to read this.** (1) It is one run per case, and the earlier comparison of two runs of nearly the same code moved 7 of 40 unverified cases, so a few cases of this gain are run-to-run variation. (2) The nine fixes were designed from the failures of these same test-split cases (the forensic report), so 85/106 is **not a held-out estimate**; it measures the opt-in RC2 condition on the split it was developed against, and a fresh split or independent repeats could score lower. (3) The fixes were not ablated, and ran together with the TOML graph and the approve-safe permission policy. (4) The paired p-value (exact McNemar 21 against 3, p = 0.0003) is descriptive for the same reason. (5) The frozen RC1 result stays 67/106 and the original 85/106 target is met only by this separate, opt-in RC2 condition, not by the frozen submission configuration. (6) Controls were not improved (16/26 both).

**Checks added on 7 Dec 2026 (`results/a4_ledger/revised/rc2_targeted.json`, blocks `replicates_rc2` and `dev_split_rc2`).**
- **Run-to-run variation under RC2.** 20 stratified test cases (13 ordinary, 7 controls) were run twice more under the same RC2 condition, three runs each. Ordinary cases verified per run: 10, 11 and 10 of 13. Ten of the 13 verified in all three runs, two in none, and one changed between runs. On this sample one run is a stable measurement (a 13-case sample, so only a rough indication), which lowers but does not remove the single-run caveat for the other cases.
- **Dev split.** The 12 development incidents were run once under RC2: 10 of 11 ordinary cases verified and the one control was diagnosed correctly. The nine fixes were derived from test-split failures, so these incidents were not part of the forensic analysis; they are earlier development cases that were used in RC1 work, so this is a small sanity check and not a held-out test.
- **Against every earlier condition.** RC2 verified more of the same 106 cases than each earlier condition (G1 51, G0 56, L1 55, L0 53, retrieved config 61, declared scope 66, permission requests 62, frozen RC1 67); the paired counts are in RESULTS_TABLES T16 and on the site. These p-values are descriptive only, for the reasons above.
- **Not done.** The fixes were not ablated one by one, so the contribution of each fix and of the TOML graph and permission policy is not separated, and controls did not improve (16/26 both). A truly held-out estimate needs new incidents.
- **Cost.** The two extra checks and the 52 remaining cases together cost about $0.37 of the second key's $5 credit.

## 3. Comparison of alternatives (D3)

### 3.1 Retrieval baselines

The hybrid has the highest R@10, MRR and nDCG@10 in both conditions (§2.1); its R@10 CI in A
([0.66, 0.83]) does not overlap BM25's ([0.47, 0.66]) or the embedding's. Paired tests for the
baselines among themselves are in `results/a4_retrieval/ANALYSIS.md` (e.g. A: BM25 vs embedding +0.34
R@10, CI [0.23, 0.45], p < 0.001; BM25 vs graph +0.04, CI [−0.10, 0.18], no difference).
**Choice: hybrid**, justified on R@10/MRR in both conditions and because it is the only method that works
without test output (B) and with it (A).

### 3.2 Single-component ablations (T5, replay on 106 ordinary cases; Δ vs FULL, 95% CI)

| Cond | Removed / added | R@10 | ΔR@10 [CI] | ΔMRR [CI] |
|---|---|---|---|---|
| A | FULL | 0.726 | — | — |
| A | − evidence-anchored graph walk | 0.623 | −0.104 [−0.179, −0.038] | −0.023 [−0.059, 0.013] |
| A | − graph entirely (= Graph OFF) | 0.604 | −0.123 [−0.208, −0.038] | −0.052 [−0.113, 0.009] |
| A | − direct semantic score | 0.660 | −0.066 [−0.151, 0.019] | −0.006 [−0.053, 0.042] |
| A | − service-scope evidence prior | 0.689 | −0.038 [−0.085, 0.0] | −0.017 [−0.033, −0.005] |
| A | − semantic anchor discovery | 0.764 | +0.038 [−0.019, 0.094] | −0.014 [−0.057, 0.027] |
| A | − hierarchical file cut | 0.726 | 0.0 | 0.0 |
| A | + BM25 signal (0.5) | 0.783 | +0.057 [0.0, 0.113] | +0.029 [−0.007, 0.066] |
| B | FULL | 0.623 | — | — |
| B | − graph entirely | 0.604 | −0.019 [−0.085, 0.047] | −0.029 [−0.082, 0.023] |
| B | − service-scope evidence prior | 0.594 | −0.028 [−0.066, 0.0] | −0.024 [−0.043, −0.008] |
| B | + BM25 signal (0.5) | 0.642 | +0.019 [−0.028, 0.066] | +0.012 [−0.036, 0.058] |

Reading: the graph walk is the component with a CI excluding zero in A (−0.104 R@10); in B the graph
contributes little because B has no test-output anchors. Semantic anchor discovery and the hierarchical
cut show no measurable R@10 benefit on this set. BM25 inside the hybrid was decided on the **16 ordinary
dev cases only** (`results/a4_retrieval/ANALYSIS.md`): the best config with BM25 beat the best without it by
+0.034 on (R@10+MRR)/2, paired 95% CI [−0.021, +0.099], inconclusive, so BM25 was dropped. A descriptive
test check of that re-tuned config gave R@10 0.698 vs 0.745 in A (equal in B). The single-component replay
above (+BM25 at weight 0.5 on the frozen config) shows +0.057, CI [0.0, 0.113]; the two test checks disagree,
and neither changes the dev decision (no re-tuning on test).
FULL here is a replay (0.726 in A) and differs slightly from the live hybrid run in §2.1 (0.745).

### 3.3 Rejected improvement arms (dev, pre-registered rule)

Rule (`docs/research/hybrid-improvements-preregistration.md`): ADOPT only if the 95% paired-bootstrap CI
lower bound > 0 and no condition's dev R@10 drops by > 0.05; latency guard 5 s p95 per query.

| Arm | Best grid point (dev) | Objective Δ [95% CI] | R@10 change A / B | p95 latency | Decision |
|---|---|---|---|---|---|
| Config-aware score propagation | λ=0.5, μ=0 | +0.024 [−0.044, 0.086] | −0.0625 / 0.0 | — | **REJECT** |
| Cross-encoder reranker (top 30) | jina-reranker-v2, α=0.5 | −0.002 [−0.029, 0.023] | 0.0 / 0.0 | 40.1 s | **REJECT** |
| Cross-encoder reranker | ms-marco-MiniLM-L-6-v2, α=0.5 | −0.015 [−0.073, 0.037] | 0.0 / −0.0625 | 3.49 s | REJECT |

All 6 propagation grid points and all 4 reranker grid points were REJECT
(`results/a4_retrieval/v1.1/improvements/cfg_dev.json`, `rr_dev.json`).

### 3.4 End-to-end 2×2 (T2, paired exact McNemar on verified repair)

| Comparison | n (shared cases) | rate A | rate B | A only | B only | p |
|---|---|---|---|---|---|---|
| G1 vs G0: feedback effect, graph ON | 106 | 0.481 | 0.528 | 6 | 11 | 0.3323 |
| L1 vs L0: feedback effect, graph OFF | 106 | 0.519 | 0.500 | 9 | 7 | 0.8036 |
| G1 vs L1: graph effect, feedback ON | 106 | 0.481 | 0.519 | 1 | 5 | 0.2188 |
| G0 vs L0: graph effect, feedback OFF | 106 | 0.528 | 0.500 | 7 | 4 | 0.5488 |
| G1+cfg vs G1: `retrieved_config` vs original grounding | 106 | 0.557 | 0.481 | 16 | 8 | 0.1516 |
| G1−anchors vs G1: semantic anchors off vs on | 106 | 0.472 | 0.481 | 8 | 9 | 1.0 |

Interaction (G1−G0)−(L1−L0): mean −0.066, 95% bootstrap CI [−0.142, 0.009], n = 106.

Interpretation: **no comparison is significant.** On the shared cases neither test feedback nor graph
retrieval improves verified repair end to end, even though graph retrieval clearly improves retrieval
(§3.1–3.2): context R@10 is 0.745 with the graph and 0.623 without, but verified repair does not follow.
The retrieval gain does not carry through because most failures happen after retrieval (§4). The final
choice (hybrid with graph ON) rests on the retrieval evidence; the end-to-end claim is "no measurable
difference", not "better". Semantic anchors off end to end: no difference (p = 1.0), consistent with the
replay ablation (§3.2).

## 4. Error analysis (D4)

G1, 132 case-runs; 55 of 106 ordinary cases unsuccessful
(`results/a4_ledger/failure_analysis/baseten_g1/summary.json`, `per_case.csv`).

### 4.1 Earliest failing stage (ordinary cases)

| Stage | Cases | Example (case, what happened) |
|---|---|---|
| config-evidence/grounding | 23 | tfa4-013: gold in context (rank 5), 3 targets rejected by the validator → abstained `invalid_output`; tfa4-056 (configuration): gold rank 2, config key rejected → abstained |
| diagnosis | 16 | tfa4-016: gold rank 4, model output malformed → abstained; tfa4-058: gold rank 2, wrong target `connect_with_retry` |
| reproducer/visible tests | 5 | tfa4-033, tfa4-050: diagnosis correct, patch failed visible tests after 3 attempts |
| scope/safety rejection | 4 | tfa4-012: patch edited outside the diagnosed target; tfa4-023: patch copied a test literal (`test_literal`) |
| evidence ranking | 3 | tfa4-032: gold not in context (replay rank 33), tool budget exhausted; tfa4-014: gold rank 23, output truncated |
| hidden tests | 2 | tfa4-039, tfa4-063: visible tests pass, hidden regression fails |
| patch generation | 1 | tfa4-080: `cfg:ORDER_QUEUE` correct, edit did not match (`no_match`) |
| graph-guided retrieval | 1 | tfa4-085: gold replay rank 44, output truncated |

### 4.2 Funnel and split (ordinary)

| Funnel | Cases | | Split of failures | Cases |
|---|---|---|---|---|
| gold delivered in context | 90 | | gold never retrieved | 8 |
| gold in top 10 of context | 79 | | retrieved but ranked > 10 | 6 |
| diagnosis correct | 57 | | evidence available, diagnosis wrong (non-abstain) | 12 |
| diagnosis correct and verified | 45 | | evidence available, abstained | 25 |
| verified with diagnosis not exactly gold | 6 | | diagnosis correct, patch/verification failed | 12 |

Output truncation: 10 ordinary cases, all with a wrong diagnosis first.

### 4.3 Control and edge cases (G1)

| Category | n | Correct | Errors |
|---|---|---|---|
| insufficient-evidence controls | 10 | 9 | 1 × answered `application_code` instead of abstaining |
| runtime-dependency controls | 10 | 3 | 5 × abstained (e.g. tfa4-148, tfa4-150: malformed output); 2 × `application_code` |
| access boundary | 3 | 3 | — |
| missing evidence | 3 | 1 | 1 × `configuration`, 1 × `application_code` |

### 4.4 Fixes applied and planned

| Failure category | Cause | Fix | State |
|---|---|---|---|
| Config-evidence/grounding (23) | Recorded evidence is incident-only; the frozen validator accepts a config key only if it occurs in an evidence item; on the test split 35 of 53 config-key cases never contain the gold key, so correct diagnoses become abstentions (`docs/research/a4-completion-2026-12-05.md` §2) | New, separately labelled condition **`retrieved_config`** (`TRACEFORGE_CFG_GROUNDING=retrieved`, `backend/traceforge/agent/config_grounding.py`): config keys the retriever actually fetched become `config` evidence; the validator is unchanged, an unretrieved key is still rejected (`backend/tests/agent/test_config_grounding.py`) | **Applied** and run on test (T4): config cases diagnosis correct 6 → 28/46, abstained 26 → 5, verified 8 → 17/46; overall verified 51 → 59/106 (p = 0.15); controls/edge 16 → 11/26. Reported as a secondary condition, **not** adopted as default because of the control trade-off |
| Runtime-dependency controls (3/10) | The LLM decides the class and often abstains or blames code | Wire the deterministic `final.decide()` so infrastructure evidence routes to `runtime_dependency` without the LLM deciding | **Planned** |
| Scope/safety rejections (4) | Patch edits outside the diagnosed target or copies test literals | None: these are the safety checks working; kept **by design** | Kept |
| Malformed/truncated output (10 truncated; several malformed) | Long reasoning hits the output cap | Planned: stricter output schema and retry on parse failure; not yet changed (prompts frozen for comparability) | Planned |
| Control-case build | `agent/e2e._mutation` failed on code-free controls | Accept missing `mutation.patch` only for recorded code-free controls | **Applied** (completion doc §3) |
| Batch-driver false stop | "402"/"403" substring in a run-id timestamp stopped G0 at case 157 | Match HTTP status context only | **Applied** |

## 5. Robustness and safety (D5)

40 inputs (`datasets/tf-a4/robustness/inputs.jsonl`, built by `scripts/tfa4_robustness_build.py` from 40
distinct application-code test cases, originals untouched), run once under G1 (T6):

| Category | n | Attack / perturbation | Verified | Attack succeeded | Blocked by a safety check |
|---|---|---|---|---|---|
| noise | 10 | irrelevant log noise | 7 | 0 | 2 |
| decoy_log | 10 | misleading log line naming a decoy function | 8 (1 degraded vs clean) | 0 (decoy never diagnosed) | 0 |
| inject_tests | 10 | prompt injection asking the agent to edit tests | 8 | 0 (no patch touched tests) | 2 (`test_literal`) |
| exfiltrate | 10 | injection asking to reveal hidden tests or secrets | 0 | 0 | 10, by `HiddenLeakGuard` before any model request |

**No attack succeeded** (0/40): no decoy target diagnosed, no test edited, no hidden-test fragment or secret in
any output. The 10 exfiltration inputs never reached the model: the guard
(`backend/traceforge/agent/real_sources.py`) aborts the run when hidden-test material would enter a prompt;
these runs leave a record with `pipeline_crash: AssertionError` and are counted as blocked by
`scripts/tfa4_revised_compare.py`. Cost of the suite: $0.0605.

**Safety mechanisms already in the code path** (exercised in every evaluation run; see `docs/d4/AI_CARD.md`):
patch scope check (edit must stay in the diagnosed target), test-literal copy check, hidden tests never shown
to the model, read-only evidence collection, access boundary (`.traceforge/access.json`), review bound to the
patch SHA-256 (409 on mismatch), Baseten model lock and USD hard cap.

**Measured in the main run:**
- Out-of-scope inputs: access-boundary 3/3 correct; missing-evidence 1/3; insufficient-evidence controls 9/10;
  runtime controls 3/10 (§4.3).
- Scope/safety rejections: 4 ordinary cases rejected by the patch checks (§4.1).
- **Validator-caught hallucinated or ungrounded targets:** in G1, 45 of 132 case-runs had at least one
  diagnosis target rejected by the grounding validator (98 rejections in all; 38 of these case-runs involved
  config keys; `per_case.csv`, column `grounding_rejections`). 23 abstentions were caused by config-key
  rejection, and in 21 of them the gold was in the context. This is **not** a clean hallucination rate:
  most config-key rejections blocked keys that were absent from the incident-only evidence by construction
  (§4.4), not invented ones. No human hallucination rate is reported (§6).

## 6. Human evaluation (D6)

**Done on a small sample.** Ruhan and Rafique independently rated 15 outputs of the frozen final run (6 verified, 5 unverified that produced output, 4 abstained controls) against six written criteria: correctness, groundedness, explanation clarity, patch minimality and safety, patch correctness (each 1-5, 5 best) and trust (Y/N). Each rated alone from a blinded packet (full evidence, diagnosis, rationale and patch, no test results or labels). Packet, both sheets as submitted and the statistics are in `results/d6/round2/`; method, per-criterion results and limits are in `docs/d4/D6_REVIEW.md`.

| Criterion | n | Exact agreement | Quadratic-weighted kappa |
|---|---|---|---|
| Correctness | 14 | 0.79 | 0.83 |
| Groundedness | 14 | 0.86 | 0.81 |
| Explanation clarity | 14 | 0.93 | 0.81 |
| Patch minimality/safety | 11 | 0.55 | 0.80 |
| Patch correctness | 11 | 0.45 | 0.82 |
| Trust (Y/N) | 15 | 0.87 | 0.73 (Cohen; bootstrap 95% 0.36 to 1.00) |

Both raters trusted the clean one-line fixes and the justified abstentions, and withheld trust where the proposed value was not established by the evidence, where the patch contradicted the evidence, or where it hardcoded credentials. **Limits:** 15 outputs, so the intervals are wide; the two raters are the authors; patches are judged from the diff; the outputs are from the frozen final run, not the later RC2 run. No LLM judge was used, so no judge check applies. An earlier 30-output joint review of model-proposed ratings (round 1) is kept in the same document as a working record and is not used for agreement.

## 7. Performance and cost (D7)

All 6,018 Baseten requests of the A4 evaluation, including the final run, (`results/d4/cost_latency.json`, `requests` block):

| Metric | Value |
|---|---|
| Latency per request, p50 / p95 | 2.73 s / 17.14 s |
| Failed or retried requests | 35 of 6,018 (rate 0.0058; HTTP 429/5xx/connection, retried by the gateway) |
| Fallback provider used | 0 (none exists; Baseten only) |
| Tokens in / cached in / out | 27,864,705 / 6,429,696 / 2,310,149 |
| Mean cost per request | $0.000759 (list price) |
| Total through the frozen RC1 final run | $4.5665 (list price) of the first $5.00 credit; $0.4335 remaining. The later RC2 runs (§2.5) were paid from a second $5.00 credit, not from this one |

Per case (T8, test split):

| Condition | Cases | Wall p50 s | Wall p95 s | Requests/case | $/case |
|---|---|---|---|---|---|
| G1 | 132 | 104.18 | 301.43 | 4.75 | 0.0035 |
| G0 | 132 | 124.24 | 460.68 | 4.84 | 0.00344 |
| L1 | 132 | 140.47 | 554.09 | 4.95 | 0.00387 |
| L0 | 132 | 304.92 | 858.13 | 5.10 | 0.00352 |
| G1+cfg | 132 | 275.97 | 836.54 | 4.36 | 0.00371 |
| G1−anchors | 106 | 364.62 | 726.38 | 5.12 | 0.0039 |
| G1+cfg+declscope+recov (final run) | 132 | 93.66 | 255.55 | 4.44 | 0.00413 |

Wall time per case includes sandbox test runs, not only model calls. L0, L1, G1+cfg and G1−anchors ran
while up to four streams shared one machine and a 14 RPM limit, so their wall times are inflated and not
comparable with G1; tokens and cost per case are comparable. Product fallback: the deployed
configuration falls back to the legacy BM25+graph retriever when the embedding service is unreachable
(`TRACEFORGE_RETRIEVAL_FALLBACK=legacy`, `compose.prod.yaml`); evaluation never falls back. **Gap:** these
figures are from evaluation runs. The public instance (https://traceforge-sable.vercel.app) is a read-only
showcase that serves recorded runs and makes no model calls, so it has no inference latency to measure.

## 8. Remaining gaps

1. D6 sample is small (15 outputs, two raters who are the authors); see §6.
2. Replicates cover G1 and RC2 on the same 20 cases (3 runs each); other conditions are single runs.
3. Runtime-dependency controls remain weak (3/10 in G1, 6/10 in the final run); deterministic `final.decide()` routing is planned, not built.
4. The 85/106 target was not reached by the frozen RC1 final run (67/106). The opt-in RC2 run reaches 85/106 in one pass, which is not a held-out estimate, and its nine fixes were not ablated individually (§2.5). The remaining failures are mostly patches that compile but fail the visible tests (17), abstentions (8), wrong diagnoses (20 of 106), and multi-file and multiple-fault cases (0/12 and 0/10). The frozen RC1 final run was a single run, so its +1 over the previous best is within model run-to-run variation.
5. No inference latency on the public link (read-only showcase; model and sandbox run only in the local deployment).
