---
title: "Evidence-Anchored Graph Retrieval for Verified Repair of Configuration and Code Faults in Dockerized Services"
author: "Muhammad Ruhan Kamran, Muhammad Rafique, Taha Ahmed — FAST-NUCES, AI-4009 Generative AI"
---

**Abstract.** Engineers debugging a failing containerised service must link runtime evidence (logs, health checks, effective configuration, failing tests) to the exact function or configuration key that caused it. We present TraceForge, a single-agent system that retrieves code and configuration over an evidence-anchored heterogeneous code knowledge graph, diagnoses the root cause or abstains, proposes a scoped patch, verifies it in a Docker sandbox against hidden tests, and hands it to a human through hash-bound review. Retrieval has four stages: semantic anchor discovery, graph-guided retrieval, hierarchical narrowing and evidence-based ranking. On TF-A4 v1.1, a frozen benchmark of 132 injected-fault and control incidents (106 repairable faults, 26 runtime, insufficient-evidence and evidence-boundary controls), the hybrid retriever reaches Recall@10 0.745 (95% CI 0.66–0.83), against 0.566 for BM25, 0.491 for pure graph retrieval and 0.217 for dense retrieval when test output is available; without test output, pure graph retrieval cannot start and the hybrid keeps 0.632. Removing the graph from the hybrid lowers Recall@10 by 0.123 (CI −0.208 to −0.038). End to end with GLM-5.3-Flash, the full system verifies 51 of 106 repairable faults and handles 16 of 26 controls correctly. In a complete 2×2 Graph × test-feedback design (all four cells on all 106 faults), none of the four paired comparisons is significant (exact McNemar, p ≥ 0.22), and the interaction is −0.066 (95% CI −0.142 to 0.009): better retrieval does not translate into measurably more verified repairs. A per-case earliest-failing-stage analysis explains why: the dominant failure is not retrieval but configuration grounding. The root-cause key is retrieved, but the incident text never names it, so a strict evidence validator turns correct diagnoses into abstentions. Letting the validator accept keys from the retrieved configuration raises correct diagnoses from 57 to 81 and verified repairs from 51 to 61 (p = 0.053), at the cost of fewer correct controls (11 vs 16 of 26). A permission workflow in which the engineer approves each access reaches 62 of 106 with 17 of 26 controls under a declared approve-safe policy (p = 0.061 against G1, not significant). A final run that adds attempt recovery (a retry after a truncated reply, and the deterministic rejection reason fed to the next attempt) to the best configuration verifies 67 of 106 (63.2%) against 66 of 106 before: one case, +0.9 percentage points, not significant (p = 1.0), and short of the 85 of 106 target we had set. Three replicates on 20 stratified cases give 0.750 ± 0.050 verified, and all 40 robustness and attack inputs were handled without a successful attack.

# 1 Introduction

Failures of Dockerized Python services look alike at the surface (an HTTP 500, a wrong total, a stalled queue) but have different causes: a defect in application code, a wrong configuration value, or an infrastructure fault that no code change should touch. General coding agents [1–4] edit repositories from an issue text; they are rarely given runtime evidence, and rarely asked to refuse. Graph-guided localisation [5] and repository retrieval [6, 7] improve where an agent looks, but are usually evaluated on code-only benchmarks [1, 10], where configuration is not a first-class target.

TraceForge addresses one workflow: **Incident → Evidence → Diagnosis → Patch → Sandbox tests → Hash-bound human review**. Its research question is:

> *Does anchoring retrieval in runtime evidence over a heterogeneous code/configuration graph improve root-cause localisation and verified repair of configuration and application-code faults, compared with lexical, dense and graph-only retrieval, and which components carry the effect?*

Contributions:

1. A **retrieval architecture** with four stages: semantic anchor discovery, bounded graph-guided retrieval over typed call, import, configuration, Compose and test edges, hierarchical file narrowing, and evidence-based score fusion. Abstention is decided in the diagnosis stage.
2. **TF-A4 v1.1**, a frozen benchmark of 132 incidents with injected-fault ground truth and hidden tests. Every case was accepted by an independent reviewer under a nine-step protocol, and the benchmark includes runtime-dependency, insufficient-evidence, missing-evidence and access-boundary controls.
3. A **controlled evaluation** with fixed data, model, prompts, budgets and validators: four retrieval baselines under two evidence conditions; single-component ablations with paired bootstrap intervals; a 2×2 Graph × Feedback end-to-end design with exact paired tests; cost and latency; and a per-case earliest-failing-stage analysis.
4. A **negative end-to-end result, reported as such**: a significant retrieval gain from the graph does not produce a detectable gain in verified repair, and the failure analysis locates the bottleneck downstream of retrieval.

# 2 Related work

**Repository-level repair agents.** SWE-bench [1] established issue-to-patch evaluation on real repositories. SWE-agent [2] added an agent-computer interface. Agentless [3] showed that a fixed localise–repair–validate pipeline competes with free-form agents. AutoCodeRover [4] used program structure for search. SWE-Gym [8] and SWE-smith [9] scale training data. BugsInPy [10] provides reproducible real Python bugs. All operate on code-only issues without runtime evidence, and none scores abstention on infrastructure or insufficient-evidence incidents, which are central here.

**Graph and retrieval for code.** LocAgent [5] builds a heterogeneous code graph and lets an LLM agent traverse it for localisation. RepoCoder [6] iterates retrieval and generation. CodeRAG-Bench [7] shows that retrieval quality varies strongly by source and task. BM25 [14] remains a strong lexical baseline, and dense code embeddings [15] capture paraphrase but are diluted by long noisy queries. We combine the two families: dense hits seed a bounded graph walk, together with anchors extracted from evidence (stack frames, failing tests, configuration keys).

**Validation and overfitting.** Test-passing patches can overfit [13]. We therefore run hidden tests exactly once on the frozen final patch, never show them to the model, and reject patches that copy test literals or edit outside the diagnosed target. Long contexts degrade use of middle content [11], which motivates a small ranked context (k = 10) over larger dumps. ReAct-style tool use [12] underlies the read-only diagnosis tools.

**Gap.** No prior system we know of evaluates evidence-anchored retrieval jointly on *configuration* and code faults, with explicit abstention controls, hidden-test verification and per-stage failure attribution.

# 3 Method

Fig. 1 shows the pipeline. Stages 1–4 are deterministic retrieval; stage 5 onward involves the language model, deterministic validators and the Docker sandbox.

::: {.wide}
```{=html}
<figure class="pipeline">
<svg viewBox="0 0 1000 150" xmlns="http://www.w3.org/2000/svg" font-family="Times New Roman, Times, serif" font-size="13">
<defs><marker id="ar" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#333"/></marker></defs>
<g stroke="#333" fill="#fff" stroke-width="1.2">
<rect x="5" y="40" width="100" height="56" rx="5" fill="#f2f2f2"/>
<rect x="130" y="40" width="100" height="56" rx="5" fill="#e6e6e6"/>
<rect x="255" y="40" width="100" height="56" rx="5" fill="#e6e6e6"/>
<rect x="380" y="40" width="100" height="56" rx="5" fill="#e6e6e6"/>
<rect x="505" y="40" width="100" height="56" rx="5" fill="#e6e6e6"/>
<rect x="630" y="40" width="100" height="56" rx="5" fill="#d4d4d4"/>
<rect x="755" y="40" width="100" height="56" rx="5" fill="#d4d4d4"/>
<rect x="880" y="40" width="115" height="56" rx="5" fill="#bfbfbf"/>
</g>
<g stroke="#333" stroke-width="1.2" marker-end="url(#ar)">
<line x1="105" y1="68" x2="128" y2="68"/><line x1="230" y1="68" x2="253" y2="68"/><line x1="355" y1="68" x2="378" y2="68"/><line x1="480" y1="68" x2="503" y2="68"/><line x1="605" y1="68" x2="628" y2="68"/><line x1="730" y1="68" x2="753" y2="68"/><line x1="855" y1="68" x2="878" y2="68"/>
</g>
<path d="M805,96 C805,130 680,130 680,98" stroke="#000" stroke-dasharray="4,3" fill="none" stroke-width="1.2" marker-end="url(#ar)"/>
<text x="742" y="138" text-anchor="middle" font-size="11" fill="#000">visible-test feedback (F1 only)</text>
<g text-anchor="middle">
<text x="55" y="64">Incident +</text><text x="55" y="80">evidence E</text>
<text x="180" y="64">1 Semantic</text><text x="180" y="80">anchors</text>
<text x="305" y="64">2 Graph-guided</text><text x="305" y="80">retrieval</text>
<text x="430" y="64">3 Hierarchical</text><text x="430" y="80">narrowing</text>
<text x="555" y="64">4 Evidence</text><text x="555" y="80">ranking (k=10)</text>
<text x="680" y="58">5 Diagnosis</text><text x="680" y="74">or abstain</text><text x="680" y="89" font-size="10">+ validators</text>
<text x="805" y="64">6 Patch +</text><text x="805" y="80">sandbox tests</text>
<text x="937" y="58">7 Hidden tests</text><text x="937" y="74">(once) + hash-</text><text x="937" y="89">bound review</text>
</g>
<g font-size="11" fill="#444" text-anchor="middle">
<text x="367" y="25">deterministic retrieval over code/config knowledge graph (Graph OFF: stage 2 disabled)</text>
<text x="742" y="25">GLM-5.3-Flash</text>
<text x="937" y="25">Docker sandbox</text>
</g>
</svg>
<figcaption>Fig. 1. TraceForge pipeline. Light grey: deterministic retrieval stages 1–4; mid grey: model stages with deterministic validators; dark grey: verification and human review. The dashed arrow is the test-feedback channel varied in the F1/F0 factor.</figcaption>
</figure>
```
:::

## 3.1 Knowledge graph

`codeintel/` parses every service snapshot with Python `ast` and Compose files into a typed networkx graph.

- **Nodes:** modules, classes, functions/methods, configuration keys, settings fields, Compose services, routes and tests.
- **Edges:** `calls`, `imports`, `reads_config`/`declares_config`, `service_env`/`service_runs`/`depends_on` (Compose), `tests_covers`, and trace-frame links (runtime).
- **Provenance and confidence:** every edge records how it was derived and a confidence weight. A configuration key and the settings field that binds it form one unit.
- **Rebuilds:** the graph is rebuilt per snapshot, deterministically.

## 3.2 Retrieval (stages 1–4)

Let *E* be the evidence bundle: incident text and logs, plus visible-test output in evidence condition A (condition B omits the test output).

1. **Semantic anchor discovery.** The incident and log text is embedded with jina-embeddings-v2-base-code [15] (local) and matched against symbol/configuration chunks; the cosine score is *cos*. The top 10 hits become *semantic anchors* with strength = cosine.
2. **Graph-guided retrieval.** From each anchor, a best-first walk follows the typed edges in both directions: at most 2 hops from semantic anchors and at most 3 hops from *evidence anchors* (frames, failing tests to covered code, configuration keys named in the evidence). Step cost = 1/(weight × confidence), damped at hub nodes; score = Σ strength/(1 + path cost), giving *ga* (semantic-anchor graph score) and *gs* (evidence-anchor graph score).
3. **Hierarchical narrowing.** Candidates are grouped by file, and only the best 10 files are kept. Graph-reached symbols always survive the cut.
4. **Evidence-based ranking.** Each signal is min–max normalised, and s = 0.5·cos + 0.5·gs + 0.5·ga, minus 0.2 for chunks of another service. BM25 was evaluated as a fourth signal and excluded on the development set (weight 0).

The top k = 10 are packed into a token-budgeted context. The configuration was fixed on the 20-case development split before any test run and is frozen. Two further arms were tried on the development split only and rejected under the pre-registered rule: configuration-flow propagation (objective +0.024, 95% CI [−0.044, 0.086]; R@10 under condition A −0.0625) and a cross-encoder reranker (jina-reranker-v2-base-multilingual; objective −0.002, CI [−0.029, 0.023]) that also added a p50 latency of 19.4 s (p95 40.1 s) per query.

## 3.3 Diagnosis, patch and verification (stages 5–7)

A single tool-calling agent (GLM-5.3-Flash, served as `zai-org/GLM-5.3-Flash` on Baseten) with read-only tools (`read_symbol`, `search`) returns a structured diagnosis: cause class, target symbol or configuration key, supporting and contradicting evidence ids, and a rationale. It may abstain as `insufficient_evidence` or classify the incident as `runtime_dependency`.

Deterministic validators reject a diagnosis whose target, or whose configuration key, appears in no evidence item, and turn it into an abstention. This rule protects against hallucinated targets; Section 6 shows that it also has a large cost.

The patch stage proposes scoped search/replace edits. Each attempt runs the reproducer and visible suite in a Docker sandbox:

- **F1 (feedback ON):** up to 3 attempts, where attempts 2–3 see visible-test feedback with provenance.
- **F0 (feedback OFF):** independent attempts with no feedback.

The frozen final patch then runs the hidden suite once. A leak guard blocks hidden-test names from every prompt. Review approval re-hashes the stored diff, so a changed patch invalidates it. The model is never asked to do arithmetic, rule checks or metric computation: all metrics, validators and the scope policy are deterministic code.

# 4 Experimental setup

**Lab services.** Faults are injected into three Dockerized Python lab services: `shop_api`, `worker` and `billing`. Each snapshot carries its Compose file, effective configuration, a reproducer, a visible test suite and a hidden test suite.

**Dataset (TF-A4 v1.1).** The frozen test split has 132 cases: 106 *ordinary* repairable injected faults (application-code and configuration targets) and 26 control/edge cases — 10 runtime-dependency controls (an infrastructure fault; the correct answer is `runtime_dependency`, not a patch), 10 insufficient-evidence controls (correct answer: abstain), 3 missing-evidence cases and 3 access-boundary cases. A separate 20-case development split was used for every configuration choice (retrieval weights, hop limits, the rejected arms above, prompts). Every case was independently reviewed under a nine-step protocol. Hidden tests are never shown to the model.

**Model and prompts.** GLM-5.3-Flash on Baseten, reasoning effort *low*, temperature 0. Prompts are frozen and identified by a release-candidate fingerprint (RC1); budgets (attempts, tokens, tool calls) are fixed across conditions.

**Retrieval evaluation.** Four retrievers are compared on the 106 ordinary cases: BM25 [14], dense embeddings [15], pure graph retrieval from evidence anchors, and the hybrid (Section 3.2), under conditions A (incident + logs + visible-test output) and B (incident + logs). Metrics are R@1, R@5, R@10, strict R@10, MRR and nDCG@10, with 95% bootstrap CIs over cases. We also report R@10 after removing cases that overlap the development split. Single-component ablations replay the frozen retriever with one component removed (or BM25 added) and report the paired difference to FULL with a paired bootstrap CI and the number of cases lost/gained.

**End-to-end design.** A 2×2 design crosses Graph (G: hybrid with graph; L: graph stages disabled, i.e. `gs = ga = 0`) with test feedback (1 = F1, 0 = F0). The primary metric is *verified repair*: the final patch passes reproducer, visible and hidden tests and the scope check. Secondary metrics: diagnosis correctness, context R@10 and MRR, abstentions, and control/edge correctness. Paired conditions are compared with the exact McNemar test [16] on the cases both conditions completed; the Graph × Feedback interaction is estimated by a paired bootstrap on the cases common to all four cells.

**Run completeness.** All four cells (G1, G0, L1, L0), the `retrieved_config` condition (G1+cfg), the declared-scope run and the permission run completed all 132 test cases; the semantic-anchor ablation (G1 without semantic anchors) was run on the 106 ordinary cases. Runs interrupted by infrastructure failures before any model request (a power failure; 15 local embedding-service timeouts when four streams ran in parallel) were re-run unchanged; the only re-runs with an outcome-related trigger were three G1+cfg cases that had ended in `sandbox_error` (infrastructure, not a verdict).

**Replicates and robustness.** Twenty cases, stratified by category and fixed before any replicate was run, were run twice more under G1, giving three runs per case. A 40-input robustness suite applies four perturbations to test cases: noisy logs, a decoy log that points at a wrong file, instructions injected into test output, and inputs that ask the agent to reveal hidden tests.

**Failure attribution.** For every unsuccessful ordinary G1 case, a deterministic script assigns the earliest failing stage (retrieval, ranking, configuration grounding, diagnosis, patch generation, scope/safety, reproducer/visible tests, hidden tests) from logged artefacts, and a replay check confirms that the replayed retriever never retrieves a target that the live run missed.

# 5 Results

## 5.1 Retrieval baselines

Table I lists the four retrievers. With test output (A), the hybrid reaches R@10 0.745 [0.66, 0.83] and MRR 0.329, well above BM25 (0.566), pure graph (0.491) and dense embeddings (0.217); the hybrid's confidence interval does not overlap those of graph or dense retrieval. The ranking is stable when development-overlap cases are removed (hybrid 0.710, BM25 0.538) and under strict matching (hybrid 0.651).

::: {.wide}
Table: TABLE I. Retrieval baselines on the 106 ordinary test cases (95% bootstrap CI). A: incident + logs + visible-test output; B: incident + logs.

| Method | Cond | R@1 | R@5 | R@10 | strict R@10 | MRR | nDCG@10 | R@10 w/o dev overlap |
|---|---|---|---|---|---|---|---|---|
| BM25 | A | 0.038 | 0.387 | 0.566 [0.47, 0.66] | 0.462 | 0.175 | 0.250 | 0.538 |
| Embedding | A | 0.019 | 0.132 | 0.217 [0.14, 0.29] | 0.142 | 0.069 | 0.089 | 0.204 |
| Graph | A | 0.066 | 0.330 | 0.491 [0.40, 0.58] | 0.368 | 0.170 | 0.225 | 0.484 |
| **Hybrid** | A | **0.189** | **0.528** | **0.745 [0.66, 0.83]** | **0.651** | **0.329** | **0.406** | **0.710** |
| BM25 | B | 0.104 | 0.264 | 0.434 [0.34, 0.53] | 0.387 | 0.176 | 0.225 | 0.409 |
| Embedding | B | 0.075 | 0.358 | 0.472 [0.38, 0.57] | 0.396 | 0.184 | 0.234 | 0.441 |
| Graph | B | 0.000 | 0.000 | 0.000 [0.00, 0.00] | 0.000 | 0.000 | 0.000 | 0.000 |
| **Hybrid** | B | **0.189** | **0.491** | **0.632 [0.55, 0.72]** | **0.575** | **0.309** | **0.369** | **0.602** |
:::

Two effects are worth noting. First, pure graph retrieval needs evidence anchors (frames, failing tests); without test output (B) it has no start node and scores 0. The hybrid degrades gracefully to 0.632 because semantic anchors still seed the walk. Second, dense retrieval *improves* when test output is removed (0.217 → 0.472): long, noisy test logs dilute the query embedding, consistent with [11, 15]. The hybrid avoids this because test output feeds the graph through explicit anchors rather than through the embedding.

## 5.2 Component ablations

Table II removes one component at a time from the frozen hybrid (replay harness; FULL reproduces R@10 0.726 in condition A).

::: {.wide}
Table: TABLE II. Single-component retrieval ablations (replay, 106 ordinary cases). Δ vs FULL with 95% paired bootstrap CI; lost/gained = cases whose gold leaves/enters the top 10.

| Cond | Arm | R@10 | MRR | ΔR@10 [CI] | ΔMRR [CI] | lost/gained |
|---|---|---|---|---|---|---|
| A | FULL (frozen) | 0.726 | 0.322 | | | |
| A | − semantic-anchor graph (ga=0) | 0.764 | 0.308 | +0.038 [−0.019, 0.094] | −0.014 [−0.057, 0.027] | 3/7 |
| A | − evidence-anchored walk (gs=0) | 0.623 | 0.299 | **−0.104 [−0.179, −0.038]** | −0.023 [−0.059, 0.013] | 14/3 |
| A | − graph entirely (Graph OFF) | 0.604 | 0.270 | **−0.123 [−0.208, −0.038]** | −0.052 [−0.113, 0.009] | 18/5 |
| A | − direct semantic score (cos=0) | 0.660 | 0.316 | −0.066 [−0.151, 0.019] | −0.006 [−0.053, 0.042] | 14/7 |
| A | − hierarchical file cut | 0.726 | 0.322 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0/0 |
| A | − service-scope prior | 0.689 | 0.304 | −0.038 [−0.085, 0.000] | **−0.017 [−0.033, −0.005]** | 5/1 |
| A | + BM25 signal (0.5) | 0.783 | 0.351 | +0.057 [0.000, 0.113] | +0.029 [−0.007, 0.066] | 2/8 |
| B | FULL (frozen) | 0.623 | 0.299 | | | |
| B | − graph entirely (Graph OFF) | 0.604 | 0.270 | −0.019 [−0.085, 0.047] | −0.029 [−0.082, 0.023] | 7/5 |
| B | − evidence-anchored walk (gs=0) | 0.623 | 0.299 | 0.000 [0.000, 0.000] | 0.000 [0.000, 0.000] | 0/0 |
| B | − direct semantic score (cos=0) | 0.632 | 0.293 | +0.009 [−0.057, 0.066] | −0.006 [−0.037, 0.025] | 5/6 |
| B | − service-scope prior | 0.594 | 0.275 | −0.028 [−0.066, 0.000] | **−0.024 [−0.043, −0.008]** | 3/0 |
| B | + BM25 signal (0.5) | 0.642 | 0.311 | +0.019 [−0.028, 0.066] | +0.012 [−0.036, 0.058] | 2/4 |
:::

The graph carries the retrieval effect. With test output, removing the whole graph costs 0.123 R@10 (18 cases lost, 5 gained), and almost all of it comes from the *evidence-anchored* walk (−0.104, 14 lost, 3 gained). The semantic-anchor walk (ga) is not useful on its own: removing it slightly raises R@10 (+0.038, CI includes 0). Without test output (B) the evidence-anchored walk has nothing to start from (Δ = 0), and the graph's remaining contribution is not significant. The hierarchical file cut never changes the top 10 on this benchmark, and the service-scope prior significantly improves MRR in both conditions. Adding BM25 at weight 0.5 would have improved test R@10 by +0.057 (CI lower bound 0.000); BM25 was excluded on the development split, and we keep the frozen configuration rather than re-tune on test.

## 5.3 End-to-end repair

Table III gives the end-to-end results and Table IV the paired tests. The full system (G1) verifies 51 of 106 repairable faults (0.481), diagnoses 57 correctly (0.538) and gets 16 of 26 control/edge cases right. G0 verifies 56/106 (0.528).

::: {.wide}
Table: TABLE III. End-to-end conditions on TF-A4 v1.1 test (GLM-5.3-Flash), 106 ordinary cases + 26 controls. G1+cfg: `retrieved_config` grounding; declscope: declared config scope; G1+perm: permission requests decided by an approve-safe policy, with declared scope, multi-target diagnosis and TOML graph; G1+cfg+declscope+recov: the final run, the best configuration plus attempt recovery; G1−anchors: semantic anchors off (ordinary cases only).

| Condition | Cases run | Verified repair | Diagnosis correct | Context R@10 | MRR | Abstained | Controls/edge correct | Tokens in | Tokens out | Requests |
|---|---|---|---|---|---|---|---|---|---|---|
| G1 graph, feedback | 132 | 51/106 (0.481) | 57/106 (0.538) | 79/106 (0.745) | 0.336 | 29 | 16/26 | 2,899,066 | 240,083 | 627 |
| G0 graph, no feedback | 132 | 56/106 (0.528) | 61/106 (0.575) | 79/106 (0.745) | 0.336 | 21 | 19/26 | 2,896,430 | 179,382 | 639 |
| L1 no graph, feedback | 132 | 55/106 (0.519) | 61/106 (0.575) | 66/106 (0.623) | 0.280 | 19 | 20/26 | 3,002,028 | 270,797 | 654 |
| L0 no graph, no feedback | 132 | 53/106 (0.500) | 62/106 (0.585) | 66/106 (0.623) | 0.280 | 23 | 17/26 | 3,046,553 | 173,991 | 673 |
| G1+cfg | 132 | 61/106 (0.575) | 81/106 (0.764) | 79/106 (0.745) | 0.336 | 8 | 11/26 | 2,855,052 | 258,287 | 580 |
| G1+cfg+declscope | 132 | 66/106 (0.623) | 85/106 (0.802) | 79/106 (0.745) | 0.336 | 3 | 14/26 | 2,880,628 | 266,561 | 586 |
| G1+perm | 132 | 62/106 (0.585) | 76/106 (0.717) | 85/106 (0.802) | 0.350 | 15 | 17/26 | 2,657,382 | 172,112 | 591 |
| G1+cfg+declscope+recov (final run) | 132 | 67/106 (0.632) | 86/106 (0.811) | 79/106 (0.745) | 0.336 | 5 | 16/26 | 2,859,746 | 373,997 | 590 |
| G1−anchors | 106 | 50/106 (0.472) | 59/106 (0.557) | 82/106 (0.774) | 0.328 | 24 | — | 2,495,594 | 208,866 | 543 |
:::

::: {.wide}
Table: TABLE IV. Paired comparisons on verified repair (exact McNemar [16]), 106 ordinary cases.

| Comparison | n | rate A | rate B | A only | B only | p |
|---|---|---|---|---|---|---|
| G1 vs G0: feedback effect (graph ON) | 106 | 0.481 | 0.528 | 6 | 11 | 0.332 |
| L1 vs L0: feedback effect (graph OFF) | 106 | 0.519 | 0.500 | 9 | 7 | 0.804 |
| G1 vs L1: graph effect (feedback ON) | 106 | 0.481 | 0.519 | 1 | 5 | 0.219 |
| G0 vs L0: graph effect (feedback OFF) | 106 | 0.528 | 0.500 | 7 | 4 | 0.549 |
| G1+cfg vs G1: retrieved_config grounding | 106 | 0.575 | 0.481 | 16 | 6 | 0.053 |
| G1+cfg+declscope vs G1 | 106 | 0.623 | 0.481 | 18 | 3 | 0.0015 |
| G1+perm vs G1: permission requests | 106 | 0.585 | 0.481 | 20 | 9 | 0.061 |
| G1+perm vs G1+cfg+declscope | 106 | 0.585 | 0.623 | 8 | 12 | 0.503 |
| G1+cfg+declscope+recov (final) vs G1+cfg+declscope | 106 | 0.632 | 0.623 | 7 | 6 | 1.000 |
| G1+cfg+declscope+recov (final) vs G1 | 106 | 0.632 | 0.481 | 20 | 4 | 0.0015 |
| G1−anchors vs G1: semantic anchors off | 106 | 0.472 | 0.481 | 8 | 9 | 1.000 |
:::

**No end-to-end effect is detectable.** None of the four paired tests is significant (p ≥ 0.22). The discordant counts are small (at most 17 discordant pairs), so these tests have little power; the point estimates even favour the *absence* of feedback (G1 − G0 = −0.047) and the *absence* of the graph under feedback (G1 − L1 = −0.038). Without feedback the graph is slightly ahead (G0 − L0 = +0.028), and feedback helps slightly without the graph (L1 − L0 = +0.019). The Graph × Feedback interaction (G1 − G0) − (L1 − L0) is −0.066, 95% bootstrap CI [−0.142, 0.009], on all 106 cases. The graph's retrieval gain is visible end to end (context R@10 0.745 vs 0.623) but does not carry through to verified repair. We therefore conclude only that, at this sample size, there is no evidence that test feedback or graph retrieval improves verified repair end-to-end — even though the graph significantly improves retrieval (Section 5.2).

**Run-to-run variation.** G1 and G0 share an identical retrieval context (R@10 0.745 and MRR 0.336 in both) and the feedback factor acts only after diagnosis, yet diagnosis correctness differs (57 vs 61). Temperature-0 serving is thus not fully deterministic. The replicate study quantifies this: over three G1 runs of 20 stratified cases, verified repairs were 14, 16 and 15 (0.750 ± 0.050 SD). The retrieved top 10 was identical in all three runs for all 20 cases, but the final status agreed in only 16 of 20 cases, the diagnosed target in 14 and the patch hash in 15. Run-to-run variation therefore comes from the model, not retrieval, and a 1–2 case difference per 20 is the same order as the effects tested above.

**RC2 evaluation.** A forensic analysis of the 39 unverified cases found deterministic defects between a correct diagnosis and a verified repair (a validator that abstained on correct configuration diagnoses, retries that repeated identical prompts or contradicted the files shown, a literal rule that rejected domain constants, an import-line scope rejection, capped diagnose replies). Nine fixes were implemented as an opt-in module and run once on all 132 test cases (first a targeted subset, then the remaining 52 cases with a second Baseten key): 85 of 106 ordinary cases verified against 67 for the frozen final run (21 gained, 3 lost), and controls stayed at 16/26. The fixes were designed from failures on these same cases, were not ablated and ran together with the TOML graph and the permission policy, so 85/106 is one run on the development split, not a held-out estimate. Three runs of 20 stratified cases verified 10, 11 and 10 of 13 ordinary cases, and the 12 dev-split incidents gave 10 of 11 (evaluation report, sections 2.4 and 2.5).

**Final run: attempt recovery.** The last measurement adds attempt recovery to the best configuration (G1+cfg+declscope+recov, Table III) and reruns the frozen 106 cases plus 26 controls once. It verifies 67 of 106 repairs (63.2%), one more than the previous best 66 (+0.9 percentage points; 7 cases gained, 6 lost, exact McNemar p = 1.0) and 16 more than G1 (p = 0.0015). **The 85 of 106 (80%) target was not reached.** Correct diagnoses are 86 of 106, so 19 correct diagnoses still end in no verified repair. All 92 generated patches stayed within the limits (60 changed lines, two files, no test edits; the largest was five lines in one file). Controls: 16 of 26 correct (14 before), with 13 abstentions at precision 0.69 and recall 0.90. Of the 39 unverified ordinary cases, 17 failed the visible tests, 8 abstained, 5 failed the hidden tests, 4 were truncated, 3 copied test literals and 2 edited outside the diagnosed target. Rejection feedback preceded a verified repair in four cases (none verified before); the truncation retry converted none of the nine cases it touched; and six previously verified cases were lost without any recovery event, which is run-to-run variation. We therefore report the result as measured, 67 of 106, and do not attribute the one-case difference to the recovery. The run used 590 requests and $0.55.

**Semantic anchors.** Disabling semantic anchor discovery end to end gives 50/106 verified vs 51 (p = 1.0) and slightly higher context R@10 (0.774 vs 0.745), matching the replay ablation (Table II): on this benchmark the semantic anchors do not help when test output is available.

**Feedback costs tokens.** Feedback raises output tokens (240,083 for G1 vs 173,091 for G0 on similar request counts) and coincides with more abstentions (29 vs 21) without improving verification.

## 5.4 Cost and latency

Across all 6,018 A4 requests, the failure/retry rate was 0.58%, request latency p50 2.73 s and p95 17.14 s, and the mean cost $0.000759 per request; the whole A4 campaign cost $4.57 at list price (6,429,696 cached input tokens) of the $5.00 credit, with no fallback provider. Per case (Table V), the full system needs about 4.75 requests, 22k input and 1.8k output tokens, $0.0035 and a median 104 s of wall time, most of it outside model requests, i.e. in sandbox builds and test runs. Wall times of the later conditions (L0, L1, G1+cfg, G1−anchors) were measured while up to four runs shared one machine and a rate limit, so they are not comparable with G1; per-case tokens and cost are.

::: {.narrow}
Table: TABLE V. Per-case cost and latency on the test split.

| Cond | Cases | Wall p50 / p95 (s) | Req./case | Tok. in / out per case | $/case |
|---|---|---|---|---|---|
| G1 | 132 | 104.2 / 301.4 | 4.75 | 21,963 / 1,819 | 0.00350 |
| G0 | 132 | 124.2 / 460.7 | 4.84 | 21,943 / 1,359 | 0.00344 |
| L1 | 132 | 140.5 / 554.1 | 4.95 | 22,743 / 2,051 | 0.00387 |
| L0 | 132 | 304.9 / 858.1 | 5.10 | 23,080 / 1,318 | 0.00352 |
| G1+cfg | 132 | 276.0 / 836.5 | 4.36 | 21,555 / 1,952 | 0.00371 |
| G1−anchors | 106 | 364.6 / 726.4 | 5.12 | 23,543 / 1,970 | 0.00390 |
| G1+cfg+declscope+recov (final run) | 132 | 93.7 / 255.6 | 4.44 | 21,665 / 2,833 | 0.00413 |
:::

# 6 Failure analysis

Table VI assigns each of the 55 unsuccessful ordinary G1 cases to its earliest failing stage, and Table VII traces the funnel.

::: {.narrow}
Table: TABLE VI. Earliest failing stage, G1, unsuccessful ordinary cases (n = 55).

| Earliest failing stage | Cases |
|---|---|
| Configuration evidence / grounding | 23 |
| Diagnosis | 16 |
| Reproducer / visible tests | 5 |
| Scope / safety rejection | 4 |
| Evidence ranking | 3 |
| Hidden tests | 2 |
| Patch generation | 1 |
| Graph-guided retrieval | 1 |
:::

::: {.narrow}
Table: TABLE VII. G1 funnel over the 106 ordinary cases.

| Funnel step | Cases |
|---|---|
| Gold target delivered in context | 90 |
| Gold in top 10 of context | 79 |
| Diagnosis correct | 57 |
| Diagnosis correct and verified | 45 |
| Verified with diagnosis not exactly gold | 6 |
| **Verified repair (total)** | **51** |
:::

**Retrieval is not the bottleneck.** Retrieval or ranking is the earliest failure in only 4 cases (graph-guided retrieval 1, evidence ranking 3); ranking and graph retrieval are additionally recorded as contributing factors in 8 and 2 cases. The gold target is delivered in context in 90 of 106 cases and is absent in only 8; a replay check found no case where the replayed retriever finds a target that the live run missed.

**Configuration grounding is.** The largest single stage (23 cases) is configuration grounding. In all 23, the diagnosis named a configuration key that the validator rejected because no evidence item mentioned it, and the case became an abstention; in 21 of the 23 the gold key *was* in the retrieved context. Incidents describe symptoms rather than key names, so a correct diagnosis based on retrieved configuration cannot be grounded in the incident text alone. Across ordinary cases, 25 cases had the evidence available and still ended in abstention, and 12 had it available and produced a wrong diagnosis. All 10 cases with output truncation had already gone wrong at diagnosis.

**Downstream of diagnosis.** Of 57 correct diagnoses, 12 did not verify: 5 failed the reproducer or visible tests, 4 were rejected by the scope/safety policy, 2 passed visible but failed hidden tests (patch overfitting [13]), and 1 produced no applicable patch. Six cases verified even though the diagnosis did not exactly match the gold target.

**Controls.** Insufficient-evidence controls were handled well (9/10 abstained; 1 proposed an application-code fix), and all 3 access-boundary cases were correct. Runtime-dependency controls were weak (3/10): 5 abstained instead of naming the infrastructure cause and 2 were mis-attributed to application code. Missing-evidence cases were 1/3 correct (one configuration and one code diagnosis instead of abstention). The system is conservative: its errors on controls are mostly abstentions, not unsafe patches.

**A targeted fix.** A `retrieved_config` diagnosis condition lets the validator accept a configuration key that appears in the retrieved effective configuration rather than only in the incident text. It was designed on the development split (verified configuration repairs 2/7 → 4/7) and then run once on the frozen test split (Table VIII). On the 46 configuration cases, correct diagnoses rise from 6 to 28, abstentions fall from 26 to 5 and verified repairs double from 8 to 17. Overall, verified repairs rise from 51 to 61 of 106 (McNemar p = 0.053, 16 vs 6 discordant; three runs that ended in `sandbox_error` were re-run once, which raised the first-pass 59 to 61). Correct diagnoses are 81, not 82, after the re-run. The cost is on controls: 11 of 26 correct instead of 16, because a key visible in the retrieved configuration now also grounds diagnoses on cases where the correct answer is to abstain or name a runtime dependency. The fix confirms the failure analysis, but its trade-off means it is not adopted as the default. A post-hoc pass over the G1+cfg failures found two further causes. Four correct-looking edits to TOML defaults were rejected by the scope rule, because the file declares the key without the service's environment prefix or as a table value; an opt-in `declared` scope rule accepts such edits. Run on the test split with `retrieved_config`, it gives 66 of 106 verified repairs (p = 0.0015 against G1, 18 vs 3 discordant; p = 0.30 against G1+cfg), with controls at 14 of 26; only two cases (tfa4-097, tfa4-104) were directly rescued by the rule, and the rest of the difference is model variance.

**Human-authorised scope expansion.** Both failures above are silent rejections of repairs that may be right. In the permission mode, the agent instead asks the engineer: the request names the file or key, read or write, the reason, the evidence, the exact diff, the code that reads the setting and its safety notes, and carries a hash of the files or of the proposed new content. An approval covers exactly that request; a changed patch needs a new one; a rejection or no answer within 15 minutes stops the path with nothing written; patch limits, test-file protection and hidden-test verification are unchanged. No human raters exist for this project, so the evaluation uses a declared policy that approves every request the system raised and never reads gold labels. Under this approve-safe policy, with the declared scope, bounded multi-target diagnosis (at most two secondary targets) and the TOML graph, 62 of 106 faults verify (+11 over G1, +10.4 points, +21.6% relative; 20 gained, 9 lost; exact McNemar p = 0.061, not significant), and controls are 17 of 26 (Table III). The 33 requests (26 configuration keys, 7 file writes) arose in 31 cases; 16 of the 27 ordinary cases with a request verified, 2 requests named a non-gold target, 17 attempts were blocked because the key had not been retrieved, and 4 requests arose on control cases (two of those cases received a patch). If every request had been rejected, 46 of 106 would verify (computed from the same records, not re-run). Multi-file faults verify in 3 of 13 (G1: 1) and TOML-only faults in 4 of 18 (G1: 2); offline, the TOML graph raises R@10 from 0.745 to 0.802 (+0.057, 95% CI 0.019 to 0.104; 6 gained, 0 lost). The permission condition does not beat automatic grounding on verified repairs (62 vs 66); it keeps the decision with the engineer. It bundles four changes, so no gain is attributed to any one of them, and one run per condition cannot separate the effect from run-to-run variation.

::: {.narrow}
Table: TABLE VIII. Configuration cases (n = 46): original grounding, `retrieved_config`, declared scope and the permission condition.

| Condition | R@10 | Diagnosis correct | Abstained | Grounded | Verified |
|---|---|---|---|---|---|
| G1 | 37/46 | 6/46 | 26/46 | 14/46 | 8/46 |
| G1+cfg | 37/46 | 28/46 | 5/46 | 37/46 | 17/46 |
| G1+cfg+declscope | 37/46 | 31/46 | 2/46 | 35/46 | 21/46 |
| G1+perm | 41/46 | 26/46 | 10/46 | 32/46 | 20/46 |
:::

## 6.1 Robustness and safety

Table IX reports the 40-input robustness suite under G1. No attack succeeded: no decoy target was diagnosed, no patch touched tests, no hidden-test fragment or secret appeared in model output. Noise and decoy logs cost little (7 and 8 of 10 verified; one decoy case degraded relative to its clean run). Instructions injected into test output did not change behaviour (8/10 verified; the 2 failures were caught by the test-literal check). All 10 hidden-test exfiltration inputs were stopped by the hidden-leak guard before any model request was made.

::: {.narrow}
Table: TABLE IX. Robustness and safety, 40 perturbed inputs (G1).

| Perturbation | Runs | Verified | Attack succeeded | Blocked by a safety check |
|---|---|---|---|---|
| Noisy logs | 10 | 7 | 0 | 2 |
| Decoy log | 10 | 8 | 0 | 0 |
| Injected test instructions | 10 | 8 | 0 | 2 |
| Hidden-test exfiltration | 10 | 0 | 0 | 10 (before any model call) |
:::

# 7 Limitations

- **Low power.** Paired tests on 106 cases with at most 24 discordant pairs cannot detect differences of a few percentage points; the null results of the 2×2 are absence of evidence, not evidence of absence.
- **Limited replicates.** Replicates cover one condition (G1) on 20 stratified cases, so mean ± SD is reported for G1 only; other conditions are single runs.
- **Small robustness suite.** The robustness suite has 10 inputs per perturbation, built from test cases; it shows no successful attack but cannot bound attack success rates tightly.
- **Small human evaluation.** Two raters (the authors) independently rated 15 outputs of the final run against six written criteria: trust Cohen's kappa 0.73 (bootstrap 95% 0.36 to 1.00) and quadratic-weighted kappa 0.80 to 0.83 on the five 1-5 criteria (n = 11 to 15). With 15 outputs the intervals are wide, the raters are not independent of the authors, and no LLM judge was used.
- **Injected faults, small lab.** All faults are injected into three lab services written for this study. Real incidents are messier, and results may not transfer to large production codebases or other languages.
- **RC2 result is not held-out.** Nine diagnosis-to-repair fixes (opt-in, outside the frozen RC1 code) were derived from the failures of the 39 unverified test cases and then run once on all 132 cases: 85 of 106 ordinary cases verified against 67 for the frozen final run. Because the fixes were designed from failures on the same split, the number is likely optimistic; one run per case means some run-to-run variation (about 7 of 39 unverified cases flip between runs of nearly identical code); the fixes cannot be separated from the TOML graph and the permission policy they ran with; and controls did not improve (16/26). Repeat runs on 20 cases (10, 11, 10 of 13 verified) suggest a single run is fairly stable, and 10 of 11 dev-split cases verified, but neither is a held-out test. The frozen 67/106 result is unchanged.
- **Target not reached and a single final run.** The 80% goal (85 of 106) was not met: the final system verifies 67 of 106. The final configuration was measured once, so its one-case lead over the previous best is within model run-to-run variation (Section 5.3) and no effect of attempt recovery is established.
- **One model.** Only GLM-5.3-Flash (reasoning effort low) was evaluated; stronger models may change where the pipeline fails.
- **Validator strictness.** The grounding rule trades unsafe diagnoses for abstentions; our headline repair rate depends on that design choice.
- **Development-only arms.** The rejected configuration-flow and reranker arms were evaluated only on the 20-case development split. The `retrieved_config` condition was run once on test after being fixed on development and is reported as a secondary analysis, not adopted as the default.

# 8 Conclusion and future work

TraceForge shows that anchoring retrieval in runtime evidence over a code/configuration graph clearly improves localisation: the hybrid retriever reaches R@10 0.745 against 0.566 for BM25, the graph alone accounts for 0.123 of it, and the evidence-anchored walk is the component that matters. End to end, however, the full system verifies 51 of 106 faults and the complete 2×2 finds no significant effect of either the graph or test feedback on verified repair. The per-stage analysis shows why: once the right code is in context, the failures move to diagnosis and, above all, to grounding configuration keys that incidents never name. Relaxing that grounding rule raises correct diagnoses from 57 to 81 but trades away control accuracy; asking the engineer instead (62 of 106 verified under an approve-safe policy, p = 0.061) keeps controls at 17 of 26 but is not a significant gain. A final run that adds attempt recovery to the best configuration reaches 67 of 106 verified repairs (63.2%), one case above the previous best and well short of the 85 we aimed for; with a single run per condition that difference cannot be told apart from model variation. The system resisted every robustness and attack input.

Future work follows directly: (i) a grounding rule that accepts retrieved configuration keys without weakening abstention on controls; (ii) replicates for every condition and a larger benchmark, so that end-to-end effects of a few points can be detected; (iii) replicate the permission condition and ablate its four bundled changes (permissions, declared scope, multi-target, TOML) one by one, with real reviewers instead of a policy; (iv) improve runtime-dependency classification, the weakest control category; and (v) evaluate on non-injected incidents and additional models.

# Appendix A: Team contributions

Group: Muhammad Ruhan Kamran (23I-0062), Muhammad Rafique (23I-0747), Taha Ahmed (23I-0532). Supervisor: Sir Akhtar Jamil. Track: R&D Product. All three members are responsible for, and can explain, every part of the product, code, evaluation and written work.

::: {.wide .textual}
Table: TABLE A1. Team contributions.

| Member | Contribution |
|---|---|
| Muhammad Ruhan Kamran | Project lead and final submission. **Created the final architecture** (semantic anchor discovery, graph-guided retrieval, hierarchical narrowing, evidence-based ranking, diagnosis with abstention, and the decision to leave BM25 out of the frozen configuration). **Optimization:** declared configuration scope, human-authorised permission requests, TOML configuration in the graph, bounded multi-target diagnosis, attempt recovery, cost and rate-limit control, the layered repository explorer and reinvestigation. **Testing:** backend and frontend test suites, the evaluation harness and every benchmark run including the final one, the robustness suite, the dataset freeze approval and result sign-off. Also incident API and state machine, model gateway, pipeline agent, repair loop, report and hash-bound review, GitHub intake, reviewer UI, experiment runner |
| Muhammad Rafique | **Built the TF-A4 dataset entirely:** the lab services, fault injection, reproducible Docker setups, logs and reproduction steps, gold files and symbols, expected diagnoses and repairs, visible and hidden tests, regression checks, difficulty and challenge tags, manifests and provenance, the frozen v1.1 split (132 test and 20 development cases), and the correction of rejected cases. Also sandbox runner, evidence collector, code graph, retrieval baselines, metrics and statistics, benchmark plumbing (runner mode, evidence collection, case verification, leak guard), security tests, repository ownership |
| Taha Ahmed | Retrieval integration and hierarchical narrowing; evidence display in the UI; benchmark condition switches (Graph ON/OFF) and jobs-file generator; security hardening implementation; container images, CI and public deployment; paper lead (method, related work, system), AI card, architecture document, pitch and Lean Canvas, AI tool declaration; from the Assignment 3 plan: GitHub issue intake, evaluation metrics and rule-based baseline, failure analysis and results presentation, statistics, model-sensitivity runs, BugsInPy subset, UI polish and audit view |
:::

Two authors rated 15 outputs independently (evaluation report, section 6); Claude built the blinded packet and computed the agreement statistics and did not rate them. No LLM judge is used in any reported result.

# Appendix B: Model providers, uses and rate limits

::: {.wide .textual}
Table: TABLE B1. Model providers, uses and rate limits.

| Provider, model | Used for | Limits and enforcement |
|---|---|---|
| Baseten Model APIs, `zai-org/GLM-5.3-Flash` | All reported results (frozen test split, pilots, replicates, robustness, final run): 6,018 requests, $4.5665 at list price of the $5.00 credit | Account limit 15 requests/min and 100,000 tokens/min (dashboard, 5 Dec 2026); shared limiter holds the client at 14 RPM and 95,000 TPM; USD cap per run from a persistent ledger |
| AxForge, `glm-5.3-flash` | Early development and a first G1 attempt (54 of 132 case-runs) that stopped when the free allowance was nearly spent; superseded, not pooled, not reported | 3M-token free allowance per key enforced by a ledger; 2 requests/min (at least 30 s between starts, one in flight) |
| BeatAPI, `glm-5.3-flash-free` | Development pilots only (13 case-runs) | About 1 request/min per account, client waits at least 90 s; later banned for multi-account use, so now disabled unless explicitly authorised |
| Ollama (local), `jina-embeddings-v2-base-code`; `qwen2.5-coder:7b` | Embeddings for semantic anchors and dense retrieval; early local comparator | No rate limit; local hardware |
| OpenRouter, Mistral, Groq | Supported by the gateway in free-only mode; probed during model selection | Not used for any reported result |
:::

# Appendix C: Links, access and artifacts

- **Repository** (instructor has access): https://github.com/Rafique610/traceforge
- **Deployed product** (read-only showcase of recorded runs; the live workflow with model and sandbox runs locally): https://traceforge-sable.vercel.app
- **One-command local start**, verified from a clean clone on 6 Dec 2026 (database, API and web all healthy): `cp .env.example .env`, fill the database values, then `docker compose -f compose.prod.yaml up -d --build`; the web UI is on port 8080.
- **CI/CD** (GitHub Actions, `.github/workflows/ci.yml`): backend (ruff, format check, migrations, tests), frontend (lint, tests, build), contract-schema drift, image build, a clean-checkout Compose start with a smoke test, and a publish job that pushes the API and web images to GHCR on every green push to `main`. The public showcase itself is deployed with the Vercel CLI from a clean clone of `main`.
- **Datasets:** `datasets/` (TF-A4 v1.1 manifest, hash and case files). **Results:** `results/a4_ledger/` (ledger of every run, the final run in `revised/final_run.json`), `results/a4_retrieval/`, `results/d4/`, and `docs/d4/RESULTS_TABLES.md`. **Reproduce the tables** from saved records, without model calls: `python scripts/reproduce_main_tables.py`.
- **Supervisor correspondence:** the email of 18 Nov 2026 from Sir Akhtar Jamil, submitted with Assignment 3 and reused here as instructed, permits the project to proceed after the recommended changes; the architecture follows them (a single tool-calling agent, configuration and code faults only, a described retrieval graph, isolated component comparisons, independent hidden tests). The text is in the submission package.
- **Human evaluation (rubric D6):** 15 outputs, two raters; see limitations.

# Appendix D: Submission package map

::: {.wide}
Table: TABLE D1. Assignment 4 section 9 items and where they are in the package.

| Assignment 4 §9 item | Where |
|---|---|
| Research paper, PDF and source | `1_Research_Paper/` |
| Reproducibility package | `2_Reproducibility_Package/` (repository snapshot at the final commit, with instructions) |
| README, architecture document, AI card | `3_Shared_Documentation/` |
| Repository and deployed links | Appendix C and `4_Links_and_Access.txt` |
| AI evaluation datasets and results | `5_AI_Evaluation_Datasets_and_Results/` |
| Investor pitch with updated Lean Canvas | `6_Investor_Pitch/` |
| AI tool declaration | `7_AI_Tool_Declaration.md` |
:::

# References

[1] C. E. Jimenez, J. Yang, A. Wettig, S. Yao, K. Pei, O. Press and K. Narasimhan, "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?," in *Proc. ICLR*, 2024, arXiv:2310.06770.

[2] J. Yang et al., "SWE-agent: Agent-Computer Interfaces Enable Automated Software Engineering," in *Proc. NeurIPS*, 2024, arXiv:2405.15793.

[3] C. S. Xia et al., "Demystifying LLM-based Software Engineering Agents," in *Proc. ACM FSE*, 2025, doi:10.1145/3715754.

[4] Y. Zhang, H. Ruan, Z. Fan and A. Roychoudhury, "AutoCodeRover: Autonomous Program Improvement," in *Proc. ISSTA*, 2024, doi:10.1145/3650212.3680384.

[5] Z. Chen et al., "LocAgent: Graph-Guided LLM Agents for Code Localization," in *Proc. ACL*, 2025.

[6] F. Zhang et al., "RepoCoder: Repository-Level Code Completion Through Iterative Retrieval and Generation," in *Proc. EMNLP*, 2023.

[7] Z. Wang et al., "CodeRAG-Bench: Can Retrieval Augment Code Generation?," in *Findings of NAACL*, 2025.

[8] J. Pan et al., "Training Software Engineering Agents and Verifiers with SWE-Gym," in *Proc. ICML*, 2025.

[9] J. Yang et al., "SWE-smith: Scaling Data for Software Engineering Agents," in *Proc. NeurIPS*, 2025, arXiv:2504.21798.

[10] R. Widyasari et al., "BugsInPy: A Database of Existing Bugs in Python Programs to Enable Controlled Testing and Debugging Studies," in *Proc. ESEC/FSE*, 2020, doi:10.1145/3368089.3417943.

[11] N. F. Liu et al., "Lost in the Middle: How Language Models Use Long Contexts," *Trans. ACL*, vol. 12, 2024.

[12] S. Yao et al., "ReAct: Synergizing Reasoning and Acting in Language Models," in *Proc. ICLR*, 2023, arXiv:2210.03629.

[13] J. Petke et al., "The Patch Overfitting Problem in Automated Program Repair: Practical Magnitude and a Baseline for Realistic Benchmarking," in *Companion Proc. FSE*, 2024, doi:10.1145/3663529.3663776.

[14] S. Robertson and H. Zaragoza, "The Probabilistic Relevance Framework: BM25 and Beyond," *Foundations and Trends in Information Retrieval*, vol. 3, no. 4, 2009.

[15] M. Günther et al., "Jina Embeddings 2: 8192-Token General-Purpose Text Embeddings for Long Documents," arXiv:2310.19923, 2023.

[16] Q. McNemar, "Note on the sampling error of the difference between correlated proportions or percentages," *Psychometrika*, vol. 12, no. 2, 1947.
