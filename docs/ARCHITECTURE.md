# TraceForge architecture

**Labels:** sections marked CURRENT describe code that exists; sections marked PROPOSED are not implemented and not approved. Last synced 2026-12-06 (permission workflow and opt-in features added).

Backend: FastAPI + SQLAlchemy/Alembic (Postgres) in `backend/traceforge/`; `main.py` only wires routers. Frontend: React reviewer UI in `frontend/`.

## Backend modules (CURRENT)
| Module | Role |
|---|---|
| `agent/` | Pipeline v5: symptom derivation, diagnosis loop (model + local read-only tools), patch stage, prompts, model gateway (`gateway.py`), providers (`axforge.py` with ledger/pacing/slots, `beatapi.py`), call log, persistence (`persist.py`, `e2e.py` CLI that stores a real run for the UI). |
| `retrieval/` | Lexical (L) and graph (G) rankers, symptom-derived anchors, corpus, token-budgeted context packing. |
| `codeintel/` | Code graph (symbols, calls, config references, compose graph, test map) used by the G arm. |
| `evidence/`, `diagnostics/` | Evidence collection (logs, health, effective config, tracebacks) with scope/basis/origin labels; deterministic hint rules emitted as FINDING items. |
| `repair/` | Edit model, scope policy, guard (leak guard), visible-test feedback, worktree, repair loop (up to 3 attempts). |
| `sandbox/` | Isolated Docker test execution (visible and hidden suites). |
| `evaluation/` | Conditions (`conditions/L0,G0,L1,G1.json`), runner, metrics, analysis, final-report tool, fingerprint gate, usage report, two-slot job scheduler. |
| `incidents/`, `reviews/`, `reports/`, `github/` | Incident state machine (illegal transitions give 409), hash-bound approve/reject review, evidence report, GitHub intake. |
| `health/` | `GET /health` (status, database up/down, version). |
| `contracts/` | Shared data shapes (CaseManifest, EvidenceBundle, ContextBundle, TestRun*, AgentRunRecord) with samples and JSON Schema. |
| API | Routers: health, incidents, github, reports, reviews, evaluation. `POST /incidents/{id}/investigate` (`investigation.py`) starts a background job (`run_case_with_repair` then `save_outcome`) and answers 202; 404 unknown incident, 409 wrong state, 422 bad input or unknown case, 503 when `TRACEFORGE_MANIFEST` or a provider key is missing. The factory is injectable (tests use a fake gateway); the default real-sandbox factory is untested live. |
| `agent/rc2/` (CURRENT, opt-in) | RC2 candidate pieces: rationale truncation, repeat guard, config-value checker (standalone), version tag; `select_chat_fn("rc1"\|"rc2")` wraps the chat function, default rc1, and nothing calls it yet. Not validated; owner approval pending. RC1 fingerprint unchanged; RC2 fingerprint in `results/rc2/rc2-fingerprint.txt`. |
| `agent/hw_monitor.py` (CURRENT) | Samples GPU and RAM during local-model runs (P5-S04). |

## Data flow of one case-run
1. Load the case from the frozen manifest; the code fingerprint and split hash are checked first (final mode).
2. Run the visible tests on the base commit; derive and redact the symptom.
3. Collect evidence and deterministic findings.
4. Retrieve context (L or G) and pack it under the token budget.
5. Diagnose: model requests through the gateway; tool calls are local; claims and targets validated.
6. Patch: model proposes scoped edits; the visible tests run in the sandbox. In `1` conditions a failed attempt yields feedback (visible-only, with provenance) for attempts 2-3.
7. Freeze the final patch; run the hidden suite once; record the AgentRunRecord (with fingerprint, feedback provenance, guard hits).
8. For review: the evidence report is persisted with the diff hash; approval re-hashes the stored diff (409 on mismatch) and refuses patches that did not reach VERIFIED.

## Conditions
Retrieval arm x feedback: L0 (lexical, none), G0 (graph, none), L1 (lexical, visible-test feedback), G1 (graph, feedback). In the final evaluation L1 and G1 start from the saved, hash-verified diagnosis of the L0/G0 run of the same case and replicate, so feedback is the only difference.

## Safeguards
- **Leak guard:** hidden-only test names are blocked everywhere; shared names are allowed only in feedback/symptom/finding spans, the model's own words and the diagnosis lines; hidden runs cannot produce feedback; the frozen patch cannot be reassigned after the hidden run.
- **Frozen split:** `datasets/manifests/test.json` is hash-checked against `test.sha256`; case selection is seeded and recorded before any model call; RC1 behaviour files are fingerprinted and a changed fingerprint stops the run.
- **Pacing (AxForge):** 30 s start-to-start per key slot, kept in a per-slot file shared across processes; Retry-After blocks the slot; no SDK or gateway retries; first failure halts the slot.
- **Ledger:** per-slot append-only token ledger (`runs/axforge_usage*.jsonl`); a request that could cross the ceiling (committed + input estimate + max output) is refused before sending. Authorization to call AxForge lives only in process memory. Details: `docs/research/dual-key-operations.md`, `docs/research/axforge-pacing-audit.md`.
- **Hash-bound review:** see step 8 above.

## Revised architecture (A4 final, CURRENT, 5 Dec 2026; ADR 0004 §4.2)

The A4 product path is the revised, evidence-anchored design. It is a single agent (no multi-agent orchestration) over a heterogeneous code knowledge graph:

```mermaid
flowchart LR
  I[Incident] --> E[Evidence<br/>logs, health, effective config,<br/>tracebacks, visible-test output]
  E --> S1[1 Semantic Anchor Discovery<br/>dense cosine, jina-code via Ollama]
  E --> S2a[Evidence anchors<br/>frames, config keys, failing tests]
  S1 --> S2[2 Graph-Guided Retrieval<br/>bounded best-first walk<br/>semantic anchors 2 hops, evidence anchors 3 hops]
  S2a --> S2
  S2 --> S3[3 Hierarchical narrowing<br/>file-level cut, top 10 files]
  S3 --> S4[4 Evidence-Based Ranking<br/>0.5 cos + 0.5 gs + 0.5 ga, service prior]
  S4 --> D[5 Diagnosis / Abstention<br/>LLM + read-only tools,<br/>claim and target validators]
  D -->|abstain| R0[Report: insufficient evidence / runtime dependency]
  D --> P[Patch<br/>scoped search/replace]
  P --> T[Sandbox tests<br/>reproducer + visible suite;<br/>F1: visible feedback, up to 3 attempts]
  T --> H[Hidden suite once<br/>never shown to the model]
  H --> V[Hash-bound human review<br/>approve/reject; no auto-deploy]
```

| Stage | Code | Deterministic or AI |
|---|---|---|
| Evidence collection, redaction, labelling | `evidence/`, `diagnostics/`, `agent/symptom.py` | deterministic |
| Knowledge graph (typed AST symbols, imports, calls, config reads/declarations, Compose service env/depends_on, test coverage; provenance + confidence per edge) | `codeintel/` (`python_ast`, `symbols`, `calls`, `config_refs`, `compose_graph`, `tests_map`, `trace_map`) | deterministic |
| 1 Semantic Anchor Discovery: top-10 dense hits of the incident/log text become graph anchors | `retrieval_next/live.py` (`dense`, `SEM_ANCHORS=10`) | embedding model (jina-embeddings-v2-base-code, local) |
| 2 Graph-Guided Retrieval: bounded walk over `calls, reads_config, declares_config, service_env, service_runs, depends_on, tests_covers, imports` (cost = 1/(weight x confidence), hub damping) | `retrieval/pure_graph.walk`, `live._graph_scores` (`SEM_HOPS=2`, `EV_HOPS=3`) | deterministic |
| 3 Hierarchical narrowing to the best 10 files (graph-reached symbols always kept) | `retrieval_next/final.rank` (`files=10`) | deterministic |
| 4 Evidence-based ranking: min-max normalised cos, evidence-graph (gs) and semantic-graph (ga) scores, weights 0.5/0.5/0.5, off-service penalty 0.2, BM25 weight 0 (excluded on dev) | `retrieval_next/final.rank`, frozen config `live.FROZEN` | deterministic |
| 5 Diagnosis / abstention: class, target, evidence ids, rationale; validators reject targets or config keys absent from the evidence | `agent/pipeline.py`, `agent/handoff.py`, `agent/tools.py` | LLM (zai-org/GLM-5.3-Flash) + deterministic validators |
| Patch + feedback (F0/F1) | `agent/repair_run.py`, `repair/` | LLM + deterministic scope policy and leak guard |
| Sandbox verification, hidden suite | `sandbox/` | deterministic |
| Report, hash-bound review | `reports/`, `reviews/` | deterministic |

Selection: `TRACEFORGE_RETRIEVAL=hybrid` (product default in `compose.prod.yaml` and `.env.example`); `TRACEFORGE_HYBRID_GRAPH=off` is the Graph OFF ablation (stages 1 and 2 skipped; dense + hierarchy + ranking only); `TRACEFORGE_RETRIEVAL_FALLBACK=legacy` lets the deployed product fall back to the legacy BM25+graph retriever when the embedder is unreachable (never set in evaluation runs). Optional `TRACEFORGE_CFG_GROUNDING=retrieved` adds retrieved config-key chunks as evidence items (secondary condition, see `docs/research/a4-completion-2026-12-05.md` §2).

Out of scope by design: infrastructure repair, deployment, automated recovery, multi-agent orchestration, CPG / Neo4j migration. Infrastructure faults appear only as read-only evidence and lead to `runtime_dependency` abstention.

Data model (Postgres): `incidents` (state machine), `reports` (evidence report + diff SHA-256), `reviews` (approve/reject bound to the hash), evaluation `runs`. Experiment records are files: `results/final/tfa4/<workload>/<condition>/…/cases/<case>.r<k>/` (`run_meta.json`, `context_sent.json`, `diagnosis.json`, `repair.json`, `requests.jsonl`, `patch.diff`), indexed by `results/a4_ledger/ledger.jsonl`.

Observability: every model call is logged (`requests.jsonl` per run; `runs/baseten_usage.jsonl` with model, case, run id, tokens, cached tokens, latency, HTTP status, cost); `run_meta.json` records prompt/code fingerprint (RC1 `ee3d8d87…`), retrieval mode, graph mode, grounding and provider/model.

## Historical: retrieval architecture before A4 (superseded)
Retrieval today is BM25 over graph-derived chunks (L) plus a 2-hop graph walk (G), rebuilt per process, with no embeddings and no persisted index; RC1 is frozen. Status 2026-11-25: the study ran offline and P5-S08 gave a preregistered NO-GO, so this CURRENT architecture is retained and ADR 0003 stays PROPOSED with the decision blank; the dense/hybrid code is only the opt-in research module `traceforge/retrieval_next`, and `traceforge/index` (incremental index) is implemented and tested but not in the product path. Code implemented by Ruhan at the owner's direction on 2026-11-25; NOT reviewed by Rafique. The study (not approved, not in the product path) would have added a dense arm, reciprocal-rank fusion and an incremental content-addressed embedding index in new modules, decided by ADR 0003 after a dev-split benchmark. See [plans/ARCHITECTURE.md](plans/ARCHITECTURE.md#retrieval-architecture-current-and-proposed-target) and [research/retrieval-architecture-review.md](research/retrieval-architecture-review.md).

## Root-cause traversal, impact report and regression validation (PROPOSED; implemented as new modules, not in the default path)
Current architecture is unchanged. Status 2026-11-25: `traceforge/analysis/` (overlay, traversal, ranker, impact report, provider `s15`) is implemented and tested (ranker preregistered NO-GO; impact GO on fixtures); the regression layer is wired only as an opt-in (`--rc rc2 --regression graph|s15`, off by default; no live model run). Code implemented by Ruhan at the owner's direction on 2026-11-25; NOT reviewed by Rafique. A **proposed** (25 Nov 2026, pending owner approval) offline follow-up adds, in new modules working on a graph copy: an overlay with evidence classes (`static`, `observed`, `inferred`, `unknown`), budgeted bidirectional traversal with a candidate ranker (P5-S12), a change-impact report with visible-test selection (P5-S15), and, conditionally and RC2 only, regression-aware validation in the repair loop (P5-S17). Evaluated against preregistered thresholds (P5-S16), not guaranteed; hidden tests never enter graph, report or feedback. See [plans/ARCHITECTURE.md](plans/ARCHITECTURE.md#root-cause-traversal-impact-report-and-regression-validation-proposed-25-nov-2026) and [research/root-cause-impact-regression-design.md](research/root-cause-impact-regression-design.md).

## Human-authorised scope expansion (CURRENT, opt-in; ADR 0005, 6 Dec 2026)

With `TRACEFORGE_PERMISSIONS=ui`, a repair that needs a configuration key the incident evidence does not name, or an edit to a permitted file outside the diagnosed target, raises a **permission request** instead of a silent rejection (`agent/permissions.py`). Requests, decisions and expiries are insert-only audit events (`permission_requested`, `permission_decided`, `permission_expired`); `permission_api.py` serves `GET /incidents/{id}/permissions`, `POST .../{request_id}/decision` and `GET /permissions/pending`. A decision must quote the SHA-256 of the request it was shown (409 otherwise). The UI shows the requests in the investigation workspace (`PermissionPanel`) and as a counter on the notification bell. The public showcase is read-only. Approved or not, the patch limits (2 files, 60 lines), test-file protection, the sandbox and the hash-bound review are unchanged. **Deterministic code decides whether a request may be raised; an engineer decides whether it is approved; the model only proposes the diagnosis and the patch.**

Related opt-in features (all outside the RC1 file set, off by default): TOML configuration as graph nodes (`TRACEFORGE_TOML_GRAPH=on`), bounded multi-target diagnosis (`TRACEFORGE_MULTI_TARGET=on`), the declared layered-config scope rule (`TRACEFORGE_CONFIG_SCOPE=declared`) and the re-index trigger (`python -m traceforge.index watch`). See `docs/d4/SYSTEM_EXPLAINED.md`.

## Attempt recovery, layered hierarchy and reinvestigation (CURRENT, 6 Dec 2026; ADR 0006)

- **Attempt recovery** (`TRACEFORGE_ATTEMPT_RECOVERY=on`, opt-in, outside the RC1 set): one retry after a truncated patch reply, and the deterministic rejection reason is fed to the next attempt. Unit-tested and measured once on the frozen split: 67/106 verified against 66/106 without it (+1 case, p = 1.0, not significant; the 85/106 target was not reached); see `docs/d4/EVALUATION_REPORT.md` §2.3.
- **RC2 diagnosis-to-repair improvements** (`TRACEFORGE_REPAIR_V2=on`, opt-in, `agent/repair_v2.py`, outside the RC1 file set; RC1 fingerprint unchanged, RC2 has its own). Nine changes derived from the forensic report (`docs/d4/REPAIR_FORENSICS.md`), installed as wrappers around module globals exactly like attempt recovery, and run under their own condition label (`..._rc2`): (1) every diagnose and patch request is persisted with its exact messages and raw reply (`prompts.jsonl`, `repair_v2.json`), no extra model request; (2) a configuration diagnosis naming a path and a key but no symbol is validated against the key in that file; (3) retry prompts state that the shown files are the original files, list every earlier attempt's outcome and never repeat an identical request; (4) D31 `test_literal` treats a literal that is the service's own domain vocabulary (identifier-like string or HTTP status code already in its base source) as legitimate, all other literals stay protected; (5) a changed import line is in scope when the diagnosed symbol uses the new name; (6) one corrective retry after a malformed or capped diagnose reply; (7) a structured repair plan with a value source after a failed attempt (a value with no source is recorded for review, never auto-approved); (8) a secondary-target candidate taken from the failing test's traceback, offered only through the existing permission workflow (a `file_write` request that must be approved; limit 2 files); (9) a configuration-origin block (every declaration/override layer and reader of the key) in the patch prompt, with the TOML graph enabled. Patch limits (60 lines, 2 files, no test edits), hidden-test isolation, approvals and control handling are unchanged. Measured results: `docs/d4/EVALUATION_REPORT.md` §2.4.
- **Layered hierarchy** (`#/hierarchy`): Repository, Service, Package, File, Class, Function, Variable / configuration key, built from the real code graph (`codeintel/hierarchy.py`, snapshot `/insights/hierarchy`). One data set behind a 3D canvas view and an SVG 2D layer view; with `?incident=<id>` a saved investigation is drawn on top.
- **Reinvestigation** (`executions.py`): a new incident per execution, in its own disposable working copy that can be browsed and deleted; the origin, dataset and frozen results are never modified. Only the confirmed Reinvestigate action calls the model.

