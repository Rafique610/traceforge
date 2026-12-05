---
title: "Evidence-Anchored Graph Retrieval for Verified Repair of Configuration and Code Faults in Dockerized Services"
author: "Muhammad Ruhan Kamran, Muhammad Rafique, Taha Ahmed — FAST-NUCES, AI-4009 Generative AI"
---

**Abstract.** Engineers debugging a failing containerised service must link runtime evidence (logs, health checks, effective configuration, failing tests) to the exact function or configuration key that caused it. We present TraceForge, a single-agent system that retrieves code and configuration over an evidence-anchored heterogeneous code knowledge graph, diagnoses the root cause or abstains, proposes a scoped patch, verifies it in a Docker sandbox against hidden tests, and hands it to a human through hash-bound review. Retrieval has four stages: semantic anchor discovery, graph-guided retrieval, hierarchical narrowing and evidence-based ranking. On TF-A4 v1.1, a frozen benchmark of 132 injected-fault and control incidents (106 repairable faults, 26 runtime, insufficient-evidence and evidence-boundary controls), the hybrid retriever reaches Recall@10 0.745 (95% CI 0.66–0.83), against 0.566 for BM25, 0.491 for pure graph retrieval and 0.217 for dense retrieval when test output is available; without test output, pure graph retrieval cannot start and the hybrid keeps 0.632. Removing the graph from the hybrid lowers Recall@10 by 0.123 (CI −0.208 to −0.038). End to end with GLM-5.3-Flash, the full system verifies 51 of 106 repairable faults and handles 16 of 26 controls correctly. In a partially completed 2×2 Graph × test-feedback design, none of the four paired comparisons is significant (exact McNemar, p ≥ 0.22): at this sample size, better retrieval does not translate into measurably more verified repairs. A per-case earliest-failing-stage analysis explains why: the dominant failure is not retrieval but configuration grounding. The root-cause key is retrieved, but the incident text never names it, so a strict evidence validator turns correct diagnoses into abstentions.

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
<rect x="130" y="40" width="100" height="56" rx="5" fill="#e6eef7"/>
<rect x="255" y="40" width="100" height="56" rx="5" fill="#e6eef7"/>
<rect x="380" y="40" width="100" height="56" rx="5" fill="#e6eef7"/>
<rect x="505" y="40" width="100" height="56" rx="5" fill="#e6eef7"/>
<rect x="630" y="40" width="100" height="56" rx="5" fill="#fbeee0"/>
<rect x="755" y="40" width="100" height="56" rx="5" fill="#fbeee0"/>
<rect x="880" y="40" width="115" height="56" rx="5" fill="#e8f3e8"/>
</g>
<g stroke="#333" stroke-width="1.2" marker-end="url(#ar)">
<line x1="105" y1="68" x2="128" y2="68"/><line x1="230" y1="68" x2="253" y2="68"/><line x1="355" y1="68" x2="378" y2="68"/><line x1="480" y1="68" x2="503" y2="68"/><line x1="605" y1="68" x2="628" y2="68"/><line x1="730" y1="68" x2="753" y2="68"/><line x1="855" y1="68" x2="878" y2="68"/>
</g>
<path d="M805,96 C805,130 680,130 680,98" stroke="#a33" stroke-dasharray="4,3" fill="none" stroke-width="1.2" marker-end="url(#ar)"/>
<text x="742" y="138" text-anchor="middle" font-size="11" fill="#a33">visible-test feedback (F1 only)</text>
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
<figcaption>Fig. 1. TraceForge pipeline. Blue: deterministic retrieval stages 1–4; orange: model stages with deterministic validators; green: verification and human review. The dashed arrow is the test-feedback channel varied in the F1/F0 factor.</figcaption>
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

**Run completeness.** G1 completed all 132 cases. G0 completed 123 (the 9 missing are insufficient-evidence controls, so all 106 ordinary cases are present). L1 completed 92 and L0 48 ordinary cases; the runs were halted by a power failure and then stopped to preserve API credit. The L0 subset is the first 48 cases in id order and is dominated by application-code faults, which are easier than configuration faults. **Absolute rates of L0 and L1 are therefore not comparable with G1/G0; only paired differences on common cases are meaningful.**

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
Table: TABLE III. End-to-end conditions on TF-A4 v1.1 test (GLM-5.3-Flash). L1 and L0 are incomplete subsets (see Section 4); their absolute rates are not comparable with G1/G0.

| Condition | Cases run | Verified repair | Diagnosis correct | Context R@10 | MRR | Abstained | Controls/edge correct | Tokens in | Tokens out | Requests |
|---|---|---|---|---|---|---|---|---|---|---|
| G1 graph, feedback | 132 | 51/106 (0.481) | 57/106 (0.538) | 79/106 (0.745) | 0.336 | 29 | 16/26 | 2,899,066 | 240,083 | 627 |
| G0 graph, no feedback | 123 | 56/106 (0.528) | 61/106 (0.575) | 79/106 (0.745) | 0.336 | 21 | 12/17 | 2,767,531 | 173,091 | 613 |
| L1 no graph, feedback | 92 | 51/92 (0.554) | 56/92 (0.609) | 58/92 (0.630) | 0.300 | 15 | — | 1,987,341 | 210,669 | 452 |
| L0 no graph, no feedback | 48 | 39/48 (0.812) | 44/48 (0.917) | 33/48 (0.688) | 0.345 | 2 | — | 774,066 | 26,644 | 188 |
:::

::: {.wide}
Table: TABLE IV. Paired comparisons on verified repair (exact McNemar [16]) on the cases both conditions completed.

| Comparison | n | rate A | rate B | A only | B only | p |
|---|---|---|---|---|---|---|
| G1 vs G0: feedback effect (graph ON) | 106 | 0.481 | 0.528 | 6 | 11 | 0.332 |
| L1 vs L0: feedback effect (graph OFF) | 48 | 0.792 | 0.812 | 2 | 3 | 1.000 |
| G1 vs L1: graph effect (feedback ON) | 92 | 0.511 | 0.554 | 1 | 5 | 0.219 |
| G0 vs L0: graph effect (feedback OFF) | 48 | 0.833 | 0.812 | 3 | 2 | 1.000 |
:::

**No end-to-end effect is detectable.** None of the four paired tests is significant (p ≥ 0.22). The discordant counts are small (at most 17 discordant pairs), so these tests have little power; the point estimates even favour the *absence* of feedback (G1 − G0 = −0.047 on 106 cases) and the *absence* of the graph under feedback (G1 − L1 = −0.043 on 92). The Graph × Feedback interaction (G1 − G0) − (L1 − L0) is −0.042, 95% bootstrap CI [−0.146, 0.062], on the 48 cases common to all four cells. We therefore conclude only that, at this sample size, there is no evidence that test feedback or graph retrieval improves verified repair end-to-end — even though the graph significantly improves retrieval (Section 5.2).

**Run-to-run variation.** G1 and G0 share an identical retrieval context (R@10 0.745 and MRR 0.336 in both) and the feedback factor acts only after diagnosis, yet diagnosis correctness differs (57 vs 61). Temperature-0 serving is thus not fully deterministic, and a difference of this size (4 cases) is comparable to the observed repair difference (5 cases). Planned three-replicate runs of the end-to-end pipeline, which would give a mean ± SD per condition, were not executed; uncertainty in this paper is expressed through bootstrap CIs and exact paired tests instead.

**Feedback costs tokens.** Feedback raises output tokens (240,083 for G1 vs 173,091 for G0 on similar request counts) and coincides with more abstentions (29 vs 21) without improving verification.

## 5.4 Cost and latency

Across all 1,963 A4 requests, the failure/retry rate was 0.36%, request latency p50 3.27 s and p95 19.39 s, and the mean cost $0.000726 per request; the whole A4 campaign cost $1.43 at list price (1,924,864 cached input tokens), with no fallback provider. Per case (Table V), the full system needs about 4.75 requests, 22k input and 1.8k output tokens, $0.0035 and a median 104 s of wall time, most of it outside model requests (request p50 3.27 s), i.e. in sandbox builds and test runs.

::: {.narrow}
Table: TABLE V. Per-case cost and latency on the test split.

| Cond | Cases | Wall p50 / p95 (s) | Req./case | Tok. in / out per case | $/case |
|---|---|---|---|---|---|
| G1 | 132 | 104.2 / 301.4 | 4.75 | 21,963 / 1,819 | 0.00350 |
| G0 | 123 | 115.4 / 319.5 | 4.98 | 22,500 / 1,407 | 0.00352 |
| L1 | 92 | 113.6 / 397.6 | 4.91 | 21,602 / 2,290 | 0.00383 |
| L0 | 48 | 214.2 / 382.1 | 3.92 | 16,126 / 555 | 0.00242 |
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

**A targeted fix.** A `retrieved_config` diagnosis condition lets the validator accept a configuration key that appears in the retrieved effective configuration rather than only in the incident text. On the development split it raised verified configuration repairs from 2/7 to 4/7. The test-split run of this condition was not executed, so we report it as a development-only result.

# 7 Limitations

- **Incomplete 2×2.** L1 (92/132) and L0 (48/132) are incomplete, and G0 lacks 9 insufficient-evidence controls. L0 is the first 48 cases by id and over-represents application-code faults, so its absolute rates (e.g. 0.812 verified) are not comparable to G1's 0.481. Paired tests on 48–106 cases with at most 17 discordant pairs cannot detect differences of a few percentage points.
- **No end-to-end replicates.** The planned three-replicate study was not run, so we cannot report mean ± SD of verified repair per condition. G1 vs G0 suggests that run-to-run variation at temperature 0 is of the same order as the effects tested.
- **No robustness suite.** The 40-input robustness and safety suite (perturbed, decoy and attack inputs) was prepared but not executed.
- **No human evaluation.** Human evaluation with independent raters (rubric D6) was not conducted; no human ratings or agreement scores are reported. Generated diagnoses are instead checked automatically against injected-fault ground truth and by deterministic evidence-grounding validators, and every patch requires an engineer's hash-bound approve/reject review in the product.
- **Injected faults, small lab.** All faults are injected into three lab services written for this study. Real incidents are messier, and results may not transfer to large production codebases or other languages.
- **One model.** Only GLM-5.3-Flash (reasoning effort low) was evaluated; stronger models may change where the pipeline fails.
- **Validator strictness.** The grounding rule trades unsafe diagnoses for abstentions; our headline repair rate depends on that design choice.
- **Development-only improvements.** The `retrieved_config` condition and the rejected configuration-flow and reranker arms were evaluated only on the 20-case development split.

# 8 Conclusion and future work

TraceForge shows that anchoring retrieval in runtime evidence over a code/configuration graph clearly improves localisation: the hybrid retriever reaches R@10 0.745 against 0.566 for BM25, the graph alone accounts for 0.123 of it, and the evidence-anchored walk is the component that matters. End to end, however, the full system verifies 51 of 106 faults and we find no significant effect of either the graph or test feedback on verified repair. The per-stage analysis shows why: once the right code is in context, the failures move to diagnosis and, above all, to grounding configuration keys that incidents never name.

Future work follows directly: (i) run the `retrieved_config` condition on the test split; (ii) complete the L1/L0 cells and the three-replicate study so that end-to-end effects can be estimated with variance; (iii) execute the 40-input robustness suite; (iv) improve runtime-dependency classification, the weakest control category; and (v) evaluate on non-injected incidents and additional models.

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
