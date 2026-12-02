# A4 claims table (P6-S05)

Every result the A4 submission may claim, and how it is regenerated. A row that cannot be regenerated on request is cut, not caveated. Written 30 Nov 2026 by Rafique's Claude-assisted session; numbers are copied from the cited files, not recomputed here.

**Dates.** No fixed dates (owner, 30 Nov 2026: complete the tasks in order). Runtime estimates below are in hours of unattended running, not calendar days.

## 1. Facts that shape every row
- **Frozen test split:** `datasets/manifests/test.json`, 151 cases, sha256 in `test.sha256` (881f2887…). 67 application_code, 60 configuration, 12 runtime_dependency, 12 insufficient_evidence. 127 have a retrieval/repair target.
- **Independence:** the 151 cases are variants of **35 fault sites** (variant groups). Independent n is 35, not 151 (`docs/research/a3-evidence-and-statistics.md` §1). D1 asks for >=100 examples: met by case count (151 / 127); every interval must be **clustered by variant group**.
- **Variation source (E2/E3).** Temperature-0 replicates were near-identical (RC1: r0=35, r1=12, r2=8; free-model repeat: identical patch hashes 18/18). So "3 seeds" adds no information. Chosen method for every A4 claim: **clustered paired bootstrap over the 35 groups** (10,000 resamples, fixed seed) plus exact McNemar on discordant pairs; the one-replicate design and the measured replicate agreement are stated in the paper. Splits are not used: 35 groups split three ways gives ~12 groups per split, too small.
- **Where data lives (gap).** On Rafique's laptop on 30 Nov: `results/final/` (RC1 records), `results/analysis/e1-test-all151/` (E1 inputs/outputs) and the AxForge usage ledger are **absent**; `runs/evidence` holds 66 dev + 14 BugsInPy bundles, 0 test bundles. These are on Ruhan's machine or must be regenerated. Until they are in the repo or a shared archive, rows that depend on them are not reproducible by both members.

## 2. Claims that already exist

| id | claim | component | metric (value) | data | command | owner | status |
|---|---|---|---|---|---|---|---|
| C1 | Graph retrieval ranks the fault location earlier than BM25 on pipeline evidence | retrieval | n=127, recall@5 L 0.209 vs G 0.402 (+0.193, clustered 95% [+0.083, +0.321]); MRR +0.048 [+0.011, +0.094]; nDCG@10 +0.044 [+0.004, +0.098]; recall@10 +0.031 [-0.035, +0.122] | test split, v5 evidence | `docs/research/a3-evidence-and-statistics.md` §"Commands" (lab_collect → analysis_symptom_evidence → retrieval.e1 → analysis_e1_bootstrap) | Rafique | HAVE, outputs not in repo → P6-S07 commits the v5 evidence so this reruns offline |
| C2 | Simple baselines find nothing on silent faults | retrieval | R0 (ripgrep) and trace_only recall@10 = 0.000 | same as C1 | same as C1 | Rafique | HAVE (same gap) |
| C3 | Rule baseline cannot diagnose silent faults | diagnosis baseline | class 14/151 (9.3%); exact target 0/127; abstains on 126/127 code+config cases | test split evidence | `scripts/analysis_e1_bootstrap.py` (calls `baselines.rules`) | Rafique | HAVE (same gap) |
| C4 | No measurable graph or feedback effect on repair at 35 sites | diagnosis + repair | fixed L0 27, G0 28, L1 28, G1 29 of 35; cause_correct L0 32 vs G0 35 (3 discordant, p=0.25); every other pair 1 discordant, p=1.0 | `results/final/final-axforge-*` (not here) | `scripts/analysis_rc1_stats.py` → `results/analysis/rc1-paired-stats/` (committed) | Ruhan (runs), Rafique (stats) | HAVE; records must be shared to regenerate |
| C5 | Model comparison: hosted model vs small local model | diagnosis + repair | n=12: glm-5.3-flash verified 10, diag correct 12, p50 24.0 s; qwen3.5-4b (ctx 12k, local) verified 4, diag correct 9, 26 invalid tool calls, p50 275.6 s, p95 406.5 s, GPU peak 4.9 GB | `results/p5s04/` (committed) | P5-S04 step doc | Ruhan | HAVE (one replicate, n=12) |
| C6 | Free-model path is reproducible | whole pipeline | 6 dev bugs × 3 runs = 18/18 correct, identical patch hashes | `runs/validation/repeat-free/` (local, git-ignored) | `scripts/live_batch.sh` | Rafique | HAVE; development tier, dev bugs → reproducibility evidence only, not accuracy |
| C7 | Real-bug set is valid | dataset | 14 of 15 BugsInPy FastAPI bugs red/green in sandbox; 1 dropped | `datasets/manifests/bugsinpy.json` | `python -m traceforge.external.validate` | Rafique | HAVE; no model result on these bugs |
| C8 | Root-cause and impact analysis on fixtures | analysis (deterministic) | see `results/analysis/rootcause-eval/summary.md` (ranker NO-GO; impact GO on fixtures) | 23 fixtures | P5-S16 step doc | Rafique | HAVE; second label check open → supporting only, not a headline |
| C9 | Retrieval benchmark on fixture repos | retrieval | `results/retrieval/review-both-2/report.md` ("engineering validation only; small n; no superiority claim") | bench repos | `task bench:retrieval SUITE=both` | Rafique | HAVE; supporting only |

## 3. Claims still to produce

| id | claim | component | metric | data | how | owner | step |
|---|---|---|---|---|---|---|---|
| C10 | Diagnosis quality of the final system | diagnosis | class accuracy, exact-target rate, abstention precision/recall, macro-F1 over 4 classes | 100 test cases (35 RC1 + 65 new) | runner, condition G1 (section 4) | Claude (runs, stats) | P5-S03, P5-S02 |
| C11 | Verified repair of the final system | repair | verified repair rate on the repairable cases of the 100 (~90); feedback attempts used | ~90 cases | runner, condition G1 (section 4) | Claude | P5-S03, P5-S02 |
| C12 | Robustness | diagnosis | accuracy and correct-abstention on out-of-scope, noisy, adversarial sets; injection success rate | derived sets | P6-S10 | Claude | P6-S10 |
| C13 | Hallucination | diagnosis + repair | share of outputs naming a non-existent file/symbol/config key | C10/C11 records | P6-S10 checker | Claude | P6-S10 |
| C14 | Human agreement | diagnosis/report | Cohen's/weighted kappa between 2 external raters; LLM-judge vs humans | ~40 sampled records | P6-S11 | Claude (analysis); Rafique + Taha (raters) | P6-S11 |
| C15 | Performance and cost | all | p50/p95 latency, cost per request, failure and fallback rate | call logs | P6-S09 | Claude | P6-S09 |
| C16 | Safety guards hold | system | each guard test fails when its guard is removed | security suite | P6-S01 | Rafique | P6-S01 |
| C17 | Errors by cause | all | categorised failure counts with examples | C10/C11 records | P6-S12 | Rafique | P6-S12 |

**Comparison of alternatives (D3), covered by:** retrieval R0 / trace_only / L / G (C1, C2); rule baseline vs LLM (C3 vs C10); feedback F0 vs F1 (C11); hosted vs local model (C5).

**Live re-run metric (rubric D):** C1, via `scripts/reproduce.py --live-retrieval` (P6-S07). Deterministic, offline, no model call.

## 4. A4 run subset (DECIDED by owner 30 Nov 2026; Ruhan runs it)
> Superseded when ADR 0004 is accepted (TF-A4-v1 replaces this subset). Owner decision, 2 Dec 2026: evaluation runs are executed by Claude, not by Ruhan (ADR 0004 §7). The text below is kept as the 30 Nov record.

Measured inputs:
- AxForge (official model `glm-5.3-flash`): mean 50.9k tokens per site for all four conditions (median 41.6k, p90 96.9k); 742,728 tokens left under the 4.8M ceiling (P5-S03 status, Ruhan's ledger). Not enough for 100 cases.
- BeatAPI free tier (`glm-5.3-flash-free`, same model family, no ceiling): 18 runs in 131 min = **7.3 min per case run** including the forced 90 s pauses (`results/analysis/free_model_live_runs.md`).
- Local qwen3.5-4b: 275.6 s median per case, 4/12 verified, 26 invalid tool calls (C5). Not the main model.

Rejected: all 151 cases × 4 conditions on the free tier (~40-43 h). It adds cases but no independent evidence: the 151 cases are variants of the same 35 sites the RC1 2×2 already covers.

Decision:
1. **Comparison of alternatives (D3)** stays the RC1 35-site 2×2 on AxForge (C4). No new 2×2 runs.
2. **D1 count (>=100):** run the final system only, condition **G1** (graph retrieval + test feedback), on **65 more test cases** on the BeatAPI free tier, one replicate, temperature 0. 35 + 65 = 100.
3. **Which 65:** from the 116 test cases not used in RC1, a stratified random sample by `cause_class` (seed 2026, proportional: about 29 application_code, 26 configuration, 5 runtime_dependency, 5 insufficient_evidence). The selection script and its output list are committed before the run starts.
4. **Runtime:** 65 × 7.3 min ≈ **8 h**, one overnight run, resumable (`--run-id` skips finished cases). Split across two keys if Ruhan has a second free-tier key; one key shared by two laptops does not help (same rate limit).
5. **Tier mixing:** the 35 RC1 G1 records are AxForge, the 65 new ones are the free tier of the same model family. Tables report the two tiers separately and pooled, and the paper says so. If time allows, re-running the 35 RC1 sites as G1 on the free tier (~4.3 h) gives 100 on one tier; optional.
6. **Ruhan shares** `results/final/` and the E1 test outputs (`results/analysis/e1-test-all151/`) so both members can regenerate C1–C4.
7. Free-tier records are written as official A4 records. This changes the rule in `results/README.md` (official = AxForge only), so **ADR 0004** records it before the run.

## 5. Proposed cuts (need owner approval; then each step's Status becomes CUT)
| Step | Reason |
|---|---|
| P5-S09 Optional reranking | Not triggered; no A4 marks depend on it |
| P5-S11 Conditional hybrid experiment | Gate not met (P5-S08 NO-GO) |
| P5-S13 Config value-flow analysis | Tier 2, not started; no claim needs it |
| P5-S14 Runtime evidence fusion | Tier 2, not started; no claim needs it |
| P5-S04 further runs | Existing n=12 comparison is enough for D3 alongside C1/C3/C11 |
| P6-S03 polish beyond the audit view | Already implemented; no further polish |
