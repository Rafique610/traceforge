---
title: "Evidence-Anchored Graph Retrieval for Verified Repair of Configuration and Code Faults in Dockerized Services"
author: "Muhammad Ruhan Kamran, Muhammad Rafique, Taha Ahmed — FAST-NUCES, AI-4009 Generative AI"
---

**Abstract.** Engineers debugging a failing containerised service must link runtime evidence (logs, health checks, effective configuration, failing tests) to the exact function or configuration key that caused it. We present TraceForge, a single-agent system that retrieves code and configuration over an evidence-anchored heterogeneous code knowledge graph, diagnoses the root cause or abstains, proposes a scoped patch, verifies it in a Docker sandbox against hidden tests, and hands it to a human through hash-bound review. Retrieval has four stages: semantic anchor discovery, graph-guided retrieval, hierarchical narrowing and evidence-based ranking. On TF-A4 v1.1, a frozen benchmark of 132 injected-fault and control incidents (106 repairable faults, 26 runtime, insufficient-evidence and evidence-boundary controls), the hybrid retriever reaches Recall@10 0.745 (95% CI 0.66–0.83), against 0.566 for BM25, 0.491 for pure graph retrieval and 0.217 for dense retrieval when test output is available. Without test output, pure graph retrieval cannot start and the hybrid keeps 0.632. End to end with GLM-5.3-Flash, we run a 2×2 Graph ON/OFF × test-feedback ON/OFF design, single-component ablations, a configuration-evidence condition, three-run replicates and a 40-input robustness suite. We report verified repair, diagnosis accuracy, abstention, cost and latency, and we locate each failure at its earliest pipeline stage. The dominant failure is not retrieval but configuration grounding: the root-cause key is retrieved but the incident text never names it, so a strict evidence validator turns correct diagnoses into abstentions.

# 1 Introduction

Failures of Dockerized Python services look alike at the surface (an HTTP 500, a wrong total, a stalled queue) but have different causes: a defect in application code, a wrong configuration value, or an infrastructure fault that no code change should touch. General coding agents [1–4] edit repositories from an issue text; they are rarely given runtime evidence, and rarely asked to refuse. Graph-guided localisation [5] and repository retrieval [6, 7] improve where an agent looks, but are usually evaluated on code-only benchmarks [1, 10], where configuration is not a first-class target.

TraceForge addresses one workflow: **Incident → Evidence → Diagnosis → Patch → Sandbox tests → Hash-bound human review**. Its research question is:

> *Does anchoring retrieval in runtime evidence over a heterogeneous code/configuration graph improve root-cause localisation and verified repair of configuration and application-code faults, compared with lexical, dense and graph-only retrieval, and which components carry the effect?*

Contributions:

1. A **revised retrieval architecture** with four stages: semantic anchor discovery, bounded graph-guided retrieval over typed call, import, configuration, Compose and test edges, hierarchical file narrowing, and evidence-based score fusion. Abstention is decided in the diagnosis stage.
2. **TF-A4 v1.1**, a frozen benchmark of 132 incidents with injected-fault ground truth and hidden tests. Every case was accepted by an independent reviewer under a nine-step protocol, and the benchmark includes runtime-dependency, insufficient-evidence, missing-evidence and access-boundary controls.
3. A **controlled evaluation** with fixed data, model, prompts, budgets and validators:
   - four retrieval baselines under two evidence conditions;
   - the supervisor's 2×2 Graph × Feedback design;
   - single-component ablations;
   - replicates, robustness and cost;
   - a per-case earliest-failing-stage analysis.

# 2 Related work

**Repository-level repair agents.** SWE-bench [1] established issue-to-patch evaluation on real repositories. SWE-agent [2] added an agent-computer interface. Agentless [3] showed that a fixed localise–repair–validate pipeline competes with free-form agents. AutoCodeRover [4] used program structure for search. SWE-Gym [8] and SWE-smith [9] scale training data. All operate on code-only issues without runtime evidence, and none scores abstention on infrastructure or insufficient-evidence incidents, which are central here.

**Graph and retrieval for code.** LocAgent [5] builds a heterogeneous code graph and lets an LLM agent traverse it for localisation. RepoCoder [6] iterates retrieval and generation. CodeRAG-Bench [7] shows that retrieval quality varies strongly by source and task. BM25 [14] remains a strong lexical baseline, and dense code embeddings [15] capture paraphrase but are diluted by long noisy queries. We combine the two families: dense hits seed a bounded graph walk, together with anchors extracted from evidence (stack frames, failing tests, configuration keys).

**Validation and overfitting.** Test-passing patches can overfit [13]. We therefore run hidden tests exactly once on the frozen final patch, never show them to the model, and reject patches that copy test literals or edit outside the diagnosed target. Long contexts degrade use of middle content [11], which motivates a small ranked context (k = 10) over larger dumps. ReAct-style tool use [12] underlies the read-only diagnosis tools.

**Gap.** No prior system we know of evaluates evidence-anchored retrieval jointly on *configuration* and code faults, with explicit abstention controls, hidden-test verification and per-stage failure attribution.

# 3 Method

## 3.1 Knowledge graph

`codeintel/` parses every service snapshot with Python `ast` and Compose files into a typed networkx graph.

- **Nodes:** modules, classes, functions/methods, configuration keys, settings fields, Compose services, routes and tests.
- **Edges:** `calls`, `imports`, `reads_config`/`declares_config`, `service_env`/`service_runs`/`depends_on` (Compose), `tests_covers`, and trace-frame links (runtime).
- **Provenance and confidence:** every edge records how it was derived and a confidence weight. A configuration key and the settings field that binds it form one unit.
- **Rebuilds:** the graph is rebuilt per snapshot, deterministically.

## 3.2 Retrieval (stages 1–4)

Let *E* be the evidence bundle (incident text and logs; plus visible-test output in evidence condition A).

1. **Semantic Anchor Discovery.**
   - The incident and log text is embedded with jina-embeddings-v2-base-code [15] (local) and matched against symbol/config chunks; the cosine score is *cos*.
   - The top 10 hits become *semantic anchors* with strength = cosine.
2. **Graph-Guided Retrieval.**
   - From each anchor, a best-first walk follows the typed edges above in both directions: at most 2 hops from semantic anchors and at most 3 hops from *evidence anchors* (frames, failing tests to covered code, configuration keys named in the evidence).
   - Step cost = 1/(weight × confidence), damped at hub nodes.
   - score = Σ strength/(1 + path cost), giving *ga* (semantic-anchor graph score) and *gs* (evidence-anchor graph score).
3. **Hierarchical narrowing.** Candidates are grouped by file, and only the best 10 files are kept. Graph-reached symbols always survive the cut.
4. **Evidence-based ranking.** Each signal is min–max normalised, and s = 0.5·cos + 0.5·gs + 0.5·ga, minus 0.2 for chunks of another service. BM25 was evaluated as a fourth signal and excluded on the development set (weight 0).

The top k = 10 are packed into a token-budgeted context. The configuration was fixed on the 20-case development split before any test run, and is frozen (`retrieval_next/live.FROZEN`).

## 3.3 Diagnosis, patch and verification (stage 5 onward)

A single tool-calling agent (GLM-5.3-Flash [model card: zai-org/GLM-5.3-Flash]) with read-only tools (`read_symbol`, `search`) returns a structured diagnosis: cause class, target symbol or configuration key, supporting and contradicting evidence ids, and a rationale. It may abstain as `insufficient_evidence` or `runtime_dependency`.

Deterministic validators reject a diagnosis whose target, or whose configuration key, appears in no evidence item. They turn it into an abstention.

The patch stage proposes scoped search/replace edits. Each attempt runs the reproducer and visible suite in a Docker sandbox:

- **F1:** up to 3 attempts, where attempts 2–3 see visible-test feedback with provenance.
- **F0:** independent attempts with no feedback.

The frozen final patch then runs the hidden suite once. A leak guard blocks hidden-test names from every prompt. Review approval re-hashes the stored diff, so a changed patch invalidates it.

The model is never asked to do arithmetic, rule checks or metric computation. All metrics, validators and the scope policy are deterministic code.
