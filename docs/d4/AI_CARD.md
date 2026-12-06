# AI card: TraceForge (A4 final, rubric F3)

TraceForge is a single agent that diagnoses reproducible failures in Dockerized Python services, proposes a scoped patch, verifies it in a sandbox and hands it to an engineer for review. It has two learned components (an embedding model and an LLM); everything else is deterministic code. Architecture: [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md), section "Revised architecture".

## Shared evaluation data

- **Benchmark:** TF-A4 v1.1, frozen, 132 cases (manifest `datasets/manifests/tf-a4-v1.1.json`):
  106 repairable faults (ordinary), 3 missing-evidence edge cases, 3 access-boundary edge cases, 10 runtime-dependency controls, 10 insufficient-evidence controls.
- **Dev split:** 20 separate cases (TF-A4-dev, `datasets/manifests/tf-a4-dev.json`), used only for tuning and the pilot; never reported.
- **Origin:** synthetic faults injected into three lab services (`lab/`). Cases were built by Rafique and Taha and reviewed independently; the evaluated model was not used to write, validate or label cases.
- **Retrieval conditions:** A = incident + logs + stack trace + failing-test output; B = incident + logs only.

## (a) Semantic anchor discovery / dense retrieval

| Item | Value |
|---|---|
| Model | jina-embeddings-v2-base-code, served by local Ollama (tag `unclemusclez/jina-embeddings-v2-base-code`) |
| Purpose | Embed the incident/log text; the top-10 dense hits become anchors for the graph walk (stage 1), and the cosine score is one ranking signal (stage 4) |
| Data | Code chunks of the lab service under investigation; incident text. Runs locally, nothing leaves the machine |
| Training | None; pretrained model used as is |

Results (106 ordinary cases, from `results/a4_retrieval/v1.1/summary.md`):

| Method | Cond | R@1 | R@10 | MRR |
|---|---|---|---|---|
| embedding alone | A | 0.019 | 0.217 | 0.069 |
| embedding alone | B | 0.075 | 0.472 | 0.184 |

Single-component ablations inside the full hybrid (replay over recorded features, `component_ablation_single.json`; dR@10 with 95% CI):

| Removed | Cond A dR@10 | Cond B dR@10 |
|---|---|---|
| semantic anchor discovery | +0.038 [-0.019, 0.094] | -0.019 [-0.085, 0.047] |
| direct semantic score (cos) | -0.066 [-0.151, 0.019] | +0.009 [-0.057, 0.066] |

Limitations: alone it is the weakest retriever in condition A; no single-component removal of the embedding signal has a CI that excludes zero, so its individual contribution is not established. Hybrid needs Ollama reachable; the deployed product can fall back to the legacy BM25+graph retriever (`TRACEFORGE_RETRIEVAL_FALLBACK=legacy`, never set in evaluation runs).

## (b) Hybrid retrieval (whole retrieval stack)

| Item | Value |
|---|---|
| Models | Only (a). All other parts are deterministic |
| Deterministic parts | Knowledge graph built from AST symbols, imports, calls, config reads/declarations, Compose service env/depends_on, test coverage; bounded best-first graph walk (semantic anchors 2 hops, evidence anchors 3 hops); hierarchical cut to the best 10 files; evidence-based ranking (min-max normalised cos, evidence-graph and semantic-graph scores, weights 0.5/0.5/0.5, off-service penalty 0.2, BM25 weight 0) |
| Purpose | Put the faulty code or config into the model's context, ranked |
| Selection | `TRACEFORGE_RETRIEVAL=hybrid` (product default) |

Results (106 ordinary cases, `summary.md`, 95% CI in brackets):

| Method | Cond | R@1 | R@5 | R@10 | MRR | nDCG@10 |
|---|---|---|---|---|---|---|
| BM25 | A | 0.038 | 0.387 | 0.566 [0.47, 0.66] | 0.175 | 0.250 |
| embedding | A | 0.019 | 0.132 | 0.217 [0.14, 0.29] | 0.069 | 0.089 |
| graph | A | 0.066 | 0.330 | 0.491 [0.40, 0.58] | 0.170 | 0.225 |
| **hybrid** | A | **0.189** | **0.528** | **0.745 [0.66, 0.83]** | **0.329** | **0.406** |
| BM25 | B | 0.104 | 0.264 | 0.434 [0.34, 0.53] | 0.176 | 0.225 |
| embedding | B | 0.075 | 0.358 | 0.472 [0.38, 0.57] | 0.184 | 0.234 |
| graph | B | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| **hybrid** | B | **0.189** | **0.491** | **0.632 [0.55, 0.72]** | **0.309** | **0.369** |

Ablations (condition A, replay; full replay R@10 0.726): removing the graph entirely gives dR@10 -0.123 [-0.208, -0.038]; removing the evidence-anchored graph walk gives -0.104 [-0.179, -0.038]. In condition B (no stack trace) the graph walk has no evidence anchors and its removal changes nothing (dR@10 0.000). Adding BM25 at weight 0.5 would give +0.057 [0.000, 0.113] in A; it was excluded on the dev split and not re-tuned on test.

In the end-to-end G1 run, the gold target was delivered in context for 90/106 cases and in the top 10 for 79/106 (MRR 0.336).

Limitations: graph alone fails completely without evidence anchors (condition B); the hierarchical file cut had no measurable effect on this benchmark.

## (c) Diagnosis and abstention LLM

| Item | Value |
|---|---|
| Model | `zai-org/GLM-5.3-Flash` on Baseten Model APIs (`https://inference.baseten.co/v1`), reasoning effort low |
| Prompt/code fingerprint | RC1 `ee3d8d873a6e939451650d031a919799138e621859f79bdd91994af3f6456b51` |
| Purpose | From evidence and retrieved context, output a class, target, evidence ids and rationale, or abstain (insufficient evidence / runtime dependency) |
| Tools | Read-only local tools; deterministic validators check claims and targets |
| Training | None; hosted model, prompted only |

End-to-end results (full architecture, condition G1, `results/a4_ledger/failure_analysis/baseten_g1/summary.json`):

| Group | Result |
|---|---|
| Ordinary: diagnosis correct | 57/106 |
| Control: insufficient_evidence (should abstain) | 9/10 |
| Control: runtime_dependency | 3/10 (5 abstained, 2 called application_code) |
| Edge: access_boundary | 3/3 |
| Edge: missing_evidence | 1/3 |

Earliest failing stage for the 55 unverified ordinary cases: config-evidence grounding 23, diagnosis 16, reproducer/visible tests 5, scope/safety rejection 4, evidence ranking 3, hidden tests 2, patch generation 1, graph-guided retrieval 1. Of the 25 abstentions with evidence available, 23 were caused by the config-key validator rejecting a key (21 of these with the gold target in context).

## (d) Patch generation LLM

| Item | Value |
|---|---|
| Model | Same as (c): `zai-org/GLM-5.3-Flash`, Baseten, same fingerprint |
| Purpose | Produce a scoped search/replace patch for the diagnosed target; up to 3 attempts with visible-test feedback (F1) |
| Verification | Reproducer + visible suite in a sandbox, then the hidden suite once |

Results (G1): **51/106 verified repairs** (45 with an exactly correct diagnosis, 6 with a diagnosis not exactly the gold target). Of the 57 correct diagnoses, 12 did not verify: 4 scope/safety rejections, 5 reproducer/visible failures, 2 hidden-suite failures, 1 patch that did not apply.

**Other conditions** (full tables in [`docs/d4/RESULTS_TABLES.md`](RESULTS_TABLES.md)):

- **2×2 Graph × Feedback** (106 ordinary cases per cell): G1 51, G0 56, L1 55, L0 53 verified. No paired comparison is significant (exact McNemar p ≥ 0.22); interaction −0.066, 95% CI [−0.142, 0.009].
- **`retrieved_config` grounding:** 61/106 verified and 81/106 correct diagnoses (vs 51 and 57), McNemar p = 0.053; controls/edge 11/26 (vs 16/26). Not adopted as default.
- **Permission requests (opt-in, ADR 0005):** the agent asks the engineer before using a config key or editing a file the incident evidence does not justify. With a declared approve-safe policy: 62/106 verified (vs 51; p = 0.061, not significant), controls 17/26. Approval is bound to a request hash and never counts as success by itself. No human reviewer was involved in the measurement.
- **RC2 targeted evaluation (6 Dec 2026):** RC2 targeted evaluation (6 Dec 2026, one run per case, not a full benchmark): 21 of the 39 cases the final run left unverified now verify, 23 of 24 sampled previously verified cases still verify, controls 12/17 against 11/17. Targeted subset, one run per case; the 39 were selected on earlier failure, so part of the gain is run-to-run variation; fixes not ablated; the frozen result 67/106 is unchanged.
- **Final benchmark (6 Dec 2026):** G1 + retrieved-config grounding + declared scope + attempt recovery verified **67/106 (63.2%)**; previous best 66/106; +1 case, +0.9 percentage points, not significant (exact McNemar p = 1.0). The 85/106 target was **not reached**. Diagnosis 86/106 (reported separately), 92/92 patches within limits, controls 16/26 (insufficient-evidence 9/10, runtime-dependency 6/10, missing-evidence 1/3, access-boundary 0/3). 590 requests, $0.5454. Rejection feedback preceded a verified repair in 4 cases; the truncation retry converted none; 6 earlier repairs were lost without a recovery event (run-to-run variation), so the +1 is not attributed to the recovery.
- **Opt-in diagnosis features:** TOML in the graph (R@10 +0.057 offline), multi-target diagnosis (at most 2 secondary targets; 3/13 multi-file verified, 1/13 in G1).
- **Semantic anchors off:** 50/106 verified (p = 1.0 vs G1).
- **Replicates** (G1, 3 runs × 20 stratified cases): 0.750 ± 0.050 verified; top-10 retrieval identical in 20/20 cases, final status agrees in 16/20.
- **Robustness** (40 perturbed/attack inputs): 0/40 attacks succeeded; all 10 hidden-test exfiltration inputs were blocked by the leak guard before any model request.

## Model providers, what each was used for, and their rate limits

Provider-specific knowledge lives only in the gateway (`backend/traceforge/agent/{baseten,axforge,beatapi}.py`, `gateway.py`); the pipeline, prompts and validators are identical for every provider, and the provider and model are part of every result's condition label, so results from different providers are never pooled. Every guard below is enforced in code and cannot be switched off by a setting.

| Provider and model | Used for | Rate and budget limits (and how they are enforced) | Volume in the A4 ledger |
|---|---|---|---|
| **Baseten Model APIs**, `zai-org/GLM-5.3-Flash` | **All reported A4 end-to-end results**: the frozen test split (G1, G0, L1, L0, G1+cfg, G1+cfg+declscope, G1+perm, G1-anchors, and the final attempt-recovery run), development pilots, the 20-case replicates and the 40-input robustness suite | Account limits read from the Baseten dashboard on 5 Dec 2026: **15 requests per minute and 100,000 tokens per minute**. One sliding-window limiter shared by every process holds the client at **14 RPM and 95,000 TPM** (never above the account limit in any 60 s); up to 8 case workers share it. A persistent usage ledger enforces a USD cap per run (the paid credit: $4.50, raised by the owner to the full $5.00 for the final run). 429/5xx/connection errors are retried by the gateway; no fallback provider exists | 6,018 requests, 27.86M input and 2.31M output tokens, $4.5665 at list price; request latency p50 2.73 s, p95 17.14 s; 35 failed or retried |
| **AxForge**, `glm-5.3-flash` (same model family, earlier host) | Early development and the first, superseded attempt at the G1 test run | Free allowance of 3M tokens per key (a ledger refuses any request that could cross it); requests paced at 2 per minute (at least 30 s between starts, one request in flight machine-wide); first provider failure halts the process; a billing gate requires the owner's confirmation that only free allowance is used | The attempt reached 54 of 132 case-runs (48 finished, 6 interrupted) before the allowance was nearly spent, was **not pooled with and is not reported in any table**; the reported G1 result is the Baseten run |
| **BeatAPI**, `glm-5.3-flash-free` | Development pilots only (13 pilot case-runs, 4 Dec 2026) | Free tier, documented limit about **1 request per minute** per account; the client waits at least 90 s between requests, one in flight, halts on the first failure. BeatAPI later banned the project's evaluation accounts for using several free accounts, so the client now refuses to send anything unless an authorization record exists | No reported result |
| **Ollama (local)**, `jina-embeddings-v2-base-code`; local `qwen2.5-coder:7b` | The embedding model for semantic anchor discovery and dense retrieval (part of the product); the 7B model was an early local comparator | No rate limit; bounded by local hardware (the API falls back to the legacy BM25 + graph retriever when the embedding server is unreachable in the product; evaluation never falls back) | Embeddings are local and free; no per-token cost |
| OpenRouter, Mistral, Groq | Supported by the gateway in free-only mode and probed during model selection (research notes in `docs/research/`) | OpenRouter free models: about 50 requests per day | Not used for any reported result |

Cost per case in the final configuration is about $0.004 at list price (about 4.4 requests, 22k input and 2.8k output tokens per case), and the whole A4 campaign cost $4.5665 of the $5.00 Baseten credit.

## Operational figures (all LLM requests, `results/d4/cost_latency.json`)

| Metric | Value |
|---|---|
| Requests | 6,018 |
| Latency p50 / p95 | 2.73 s / 17.14 s |
| Failed or retried | 35 (rate 0.0058; HTTP 429/5xx/connection, retried by the gateway) |
| Cost per request (mean, list price) | USD 0.000759 |
| Total cost (list price) | USD 4.5665 of the USD 5.00 credit (final run USD 0.5454) |
| Fallback provider used | 0 (none exists) |

## Safeguards (implemented in code)

- **Leak guard:** hidden tests never enter the graph, context, prompts or feedback.
- **Hidden suite runs once** on the final patch and is never shown to the model.
- **Scope policy:** edits only within the diagnosed target; copying test literals into the patch is rejected.
- **Evidence validators** reject diagnosis targets and config keys that are not grounded in the evidence.
- **Hash-bound human review:** approve/reject is bound to the report and diff SHA-256; a mismatch returns 409. Nothing is deployed automatically.
- **Read-only evidence collection** (logs, health, effective config, tracebacks); infrastructure faults are reported, never repaired.
- **Baseten guard:** persistent spend ledger with a cap (`TRACEFORGE_BASETEN_BUDGET_USD`), model lock (only `zai-org/GLM-5.3-Flash`, no fallback model), shared rate limiter.
- **Secrets** only in the git-ignored `.env`; CI runs offline with no provider keys.

## Risks and limitations

- **Config-grounding abstentions:** 23 of the 55 ordinary failures; the validator is conservative and blocks some correct config fixes.
- **Runtime-dependency controls** are often misclassified (3/10 correct; usually abstain instead).
- **Synthetic data:** injected faults in 3 lab services; results may not transfer to real production incidents.
- **Single model:** only GLM-5.3-Flash was evaluated end to end; no cross-model comparison.
- **No human evaluation (owner decision, 5 Dec 2026):** Human evaluation with independent raters (rubric D6) was not conducted; no human ratings or agreement scores are reported. Generated diagnoses are instead checked automatically against injected-fault ground truth and by deterministic evidence-grounding validators, and every patch requires an engineer's hash-bound approve/reject review in the product.
- **AI evaluator:** case review and evaluation were run by an AI assistant (Claude), see [`AI_TOOL_DECLARATION.md`](AI_TOOL_DECLARATION.md).
- **Misuse risk:** a wrong patch could reach production if a reviewer approves without reading; the product never deploys, and every patch carries its evidence report.
