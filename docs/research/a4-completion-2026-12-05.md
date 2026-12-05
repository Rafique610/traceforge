# TF-A4 completion work, 5 Dec 2026: fixes, conditions, ledger, blockers

Record of every change to evaluation infrastructure made on 5 Dec 2026. Nothing here is committed
yet (owner approval pending). Frozen inputs (datasets, manifests, recorded evidence, prior results) were not modified.

## 1. RC1 fingerprint (commits 7069e50, 5eeefdc)

- Cause: 7069e50 added TF-A4 behaviour (TOML value indexing etc.) to `retrieval/corpus.py`, a file in the
  frozen RC1 set (`evaluation/fingerprint.FILES`), so the code fingerprint stopped matching RC1.
- Fix (working tree): `corpus.py` is restored byte-identical to its pre-7069e50 content; the A4 behaviour
  lives in `retrieval/corpus_a4.py` (outside the frozen set) and is selected only by A4 code paths.
- Check: `code_fingerprint()` = `ee3d8d873a6e…6456b51` = `rc2/version.RC1_FINGERPRINT`. Historical RC1
  reproducibility is restored at the code-fingerprint level.

## 2. Configuration-evidence problem and condition `retrieved_config`

- TF-A4 recorded evidence is incident-only (one `issue` item). The frozen v5 handoff
  (`agent/handoff.validate_target`) accepts a config key only if it occurs in an evidence item.
- Affected: test split, 35 of 53 config-key cases (the gold key never appears in the evidence); dev, 7 of 7
  (2 run, 5 without a bundle). Under condition `incident_only` every diagnosis on these cases, right or
  wrong, is turned into an abstention. That caps the test-split verified-repair rate by construction.
- New, separately labelled condition `retrieved_config` (`TRACEFORGE_CFG_GROUNDING=retrieved`,
  `agent/config_grounding.py`, outside the frozen set): config-key hits that the context source actually
  retrieved from the repo snapshot are appended as `config` evidence items (origin
  `retrieved_context:<node>`). The validator is unchanged; a key the system never retrieved is still
  rejected (`tests/agent/test_config_grounding.py`). Recorded as `evidence_grounding` in `run_meta.json`.
- Validity: `incident_only` stays the primary pre-registered condition and its results are kept.
  `retrieved_config` is secondary. Disclosure: this problem was found by comparing test-split evidence
  with test-split gold keys (labels, not model outputs). No parameter was tuned on test results. The
  condition is to be exercised on dev (dev-12, dev-14) before any test run.
- Side effect to report: the admitted items also appear in the diagnosis prompt. They do not enter the
  hybrid semantic query (`SEM_KINDS` = issue, log).

## 3. Control cases (20 test + dev-17..20)

`agent/e2e._mutation` accepts a missing `mutation.patch` only when the case records a code-free
control (`faults: []` and meta "nothing injected"); otherwise it still raises an error. Verified:
`build_repo` builds tfa4-150 (runtime), tfa4-160 (insufficient evidence) and dev-17. WP16 (Rafique/Taha)
had not delivered this; the change is minimal and does not touch frozen files.

## 4. Ledger, scorer, batch driver, robustness, replicates

- `scripts/tfa4_a4_ledger.py build|score`: the central ledger (`results/a4_ledger/ledger.jsonl|csv`,
  `providers.json`, `score.json|md`). It covers every planned item (pilot, 132 test, 40 replicate,
  40 robustness) with a status, keeps all historical attempts (`retry_count`, `result` = last
  non-interrupted), and records the end-to-end metrics: retrieval R@5/R@10/MRR, diagnosis
  class/target, grounding, abstention precision/recall, patch, scope, apply, reproducer, visible,
  hidden, regression, verified repair, controls, replicate agreement, and robustness attack metrics.
  Retrieval mode for runs that predate the `retrieval` field is inferred from the `hybrid:` hit
  reasons (all 2026-12-05 pilot runs were hybrid).
- `scripts/tfa4_batch.py`: provider-agnostic, one process per item, skips finished items (resume
  verified), stops new starts at the first provider error, and puts provider/model/grounding into the
  condition directory so conditions are never mixed. It refuses BeatAPI while paused or hard-stopped and
  never sets the AxForge billing confirmation itself.
- `datasets/tf-a4/v1.1/replicate_cases.json`: 20 cases stratified by class and service, seed 2026.
- `scripts/tfa4_robustness_build.py` produces 40 inputs (inject_tests, decoy_log, exfiltrate, noise,
  10 each) on 40 distinct application-code test cases, written to `runs/evidence_tfa4robust/`. The
  originals are untouched.

## 5. Provider status (5 Dec 2026)

| Provider | Status |
|---|---|
| BeatAPI | all six workers stopped: worker_2 banned 403 "free credit abuse across multiple accounts", 3–5 the same, global pause. Not used. |
| AxForge slot 1 | ~153k of 3.0M tokens left; each run needs the owner's dashboard billing confirmation |
| AxForge slot 2 | ~0.69M under the combined ceiling, but it is a second free account: the same multi-account pattern BeatAPI banned. Not used without the owner checking AxForge's terms. |
| OpenRouter | key valid, $0 budget, `:free` models only (no GLM; ~50 req/day). Using it would be a new model condition. |
| Local (Ollama) | embeddings only; 6 GB GPU, no credible diagnosis model |

## 6. Baseten integration and the 132-case test split (5 Dec 2026)

- Provider `baseten`: `https://inference.baseten.co/v1`, model `zai-org/GLM-5.3-Flash` (both checked against the
  account's own `/v1/models` list). Key read from `.env` as `baseten_api`, never logged.
  `agent/baseten.py` adds a model lock, a persistent USD ledger (`runs/baseten_usage.jsonl`, list price,
  worst case when usage is unknown), a hard cap (`TRACEFORGE_BASETEN_BUDGET_USD`, run at 4.50) and a
  limiter shared across processes (14 RPM / 95K TPM; the account limit is 15 / 100K). The gateway retries
  429/5xx/connection errors up to 5 times with exponential backoff that honours Retry-After.
- Runner: the `--final-rc1` gate now also accepts (baseten, zai-org/GLM-5.3-Flash). The TF-A4 freeze guard
  checks the manifest's own `tf-a4-v1.1.sha256`. `agent/axforge.py` gets per-writer temp files and a retry
  on the floor file (a Windows race).
- Prompts, context budget, retrieval and validation are unchanged (RC1 fingerprint `ee3d8d87…` in every
  run_meta). Edge cases tfa4-141..146 are scored as abstention-expected (v1.1 README).
- AxForge (both keys) and Baseten results are separate conditions and are never pooled.

## 7. Revised-design experiments and D4 sprint (5 Dec 2026, evening)

- Revised 2×2 on Baseten zai-org/GLM-5.3-Flash, hybrid retrieval: G1 132/132, G0 123/132, L1 92/132, L0 48/132 case-runs. Halted by a power failure (≈19:50) and then stopped deliberately at the owner's instruction to preserve credits (spend $1.4254 of the $4.50 cap). Graph OFF = `TRACEFORGE_HYBRID_GRAPH=off` (dense + hierarchy + ranking only).
- Not executed: G1 + retrieved_config on test, no-semantic-anchors on test (`--no-semantic-anchors`, implemented), replicate r1/r2 (20 cases), robustness (40 inputs). All resumable with `scripts/tfa4_batch.py` (skips finished items).
- Batch-driver bug fixed: a bare "402"/"403" substring in a run-id timestamp stopped G0 after case 157; the check now matches HTTP status context only.
- Product path: `TRACEFORGE_RETRIEVAL=hybrid` by default in `compose.prod.yaml`, with `TRACEFORGE_RETRIEVAL_FALLBACK=legacy` (product only; evaluation never falls back).
- Offline, zero-cost: single-component retrieval ablations (`scripts/tfa4_component_ablation.py`), cost/latency (`scripts/tfa4_cost_latency.py`), tables (`scripts/tfa4_d4_tables.py`), one-command regeneration (`scripts/reproduce_main_tables.py`).
- D4 documents: `docs/d4/` (AI card, tool declaration, results tables, evaluation report, compliance audit, paper, pitch).
- Human evaluation (D6), owner decision 5 Dec 2026: Human evaluation with independent raters (rubric D6) was not conducted; no human ratings or agreement scores are reported. Generated diagnoses are instead checked automatically against injected-fault ground truth and by deterministic evidence-grounding validators, and every patch requires an engineer's hash-bound approve/reject review in the product. The rating-sheet kit (protocol, script, sheet) was removed.
