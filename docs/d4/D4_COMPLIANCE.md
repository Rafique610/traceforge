# D4 compliance audit against the official A4 spec and rubric

Status: 5 Dec 2026. Sources: `docs/Assignment#4.pdf`, `docs/Assignment_4_Evaluation_Rubric_Form.pdf`.
Track: **R&D Product** (research paper + reproducibility package). Evidence was checked by file existence
(`ls`, `git status --short`) on 5 Dec; `docs/research/a4-requirements-traceability.md` §1 (2 Dec) is stale
and was re-checked, not copied. Status: **COMPLETE** / **PARTIAL** / **NOT COMPLETE**.

**Cross-cutting gap:** all D4 work (`docs/d4/`, `scripts/reproduce_main_tables.py` and the other new
`scripts/tfa4_*.py`, `datasets/tf-a4/robustness/`, Baseten/config-grounding code and tests, modified
`README.md`, `docs/ARCHITECTURE.md`, `compose.prod.yaml`) is **uncommitted**, awaiting the owner's approval.
Until committed, none of it is visible to the evaluator in the repository.

## Top blockers

| # | Blocker | Affects | Owner |
|---|---|---|---|
| 1 | ~~No public deployment~~ Resolved: https://traceforge-sable.vercel.app (read-only showcase; deployed from the ruhank-dev session, not by Taha) | A3 eligibility, B1, B2, C5, D7, G1 | Taha (WP13) |
| 2 | Uncommitted D4 work | every evidence row below, C1, E5 | Ruhan (approval) |
| 3 | Human evaluation with independent raters not conducted (owner decision, 5 Dec 2026) | D6 | Accepted gap (Ruhan) |
| 4 | Robustness suite and replicates not run; 2×2 incomplete (G0 123, L1 92, L0 48 of 132) | D5, E2, E3 | Claude runs; Ruhan approves spend ($3.07 left) |
| 5 | No written supervisor approval of the scope change (revised retrieval architecture); A3 feedback response written ([`A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md)) from the reused A3 supervisor email | A1, B3 | Ruhan |
| 6 | (resolved) Paper written: `docs/d4/paper/TraceForge_Paper.pdf` (6 pages) + `paper.md`/`paper.html` source | E1–E4 | — |

## A. Eligibility (no marks; failing blocks evaluation)

| Check | Evidence | Status | Gap / next action |
|---|---|---|---|
| A1 Track and scope; scope change agreed with supervisor | ADR 0004 §4.2; traceability R16 | PARTIAL | Final hybrid architecture is a significant change; supervisor email approved 2 Dec but no reply on file; no written supervisor approval exists ([`A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md) §3). Ruhan: send/obtain written agreement |
| A2 Submission complete | see §I | PARTIAL | Robustness results missing; human evaluation (D6) not conducted (owner decision) |
| A3 Access: repo for instructor; deployed product reachable | `README.md`, https://traceforge-sable.vercel.app | PARTIAL | Deployed link live; confirm instructor has repo access |
| A4 Team present | — | NOT COMPLETE (future) | All three attend demo and viva |

## B. Product completeness (20)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| B1 Core features working in the deployed product (8) | Spine incident → evidence → diagnosis → patch → sandbox → hash-bound review; `docs/ARCHITECTURE.md`; G1 51/106 verified repairs | PARTIAL | Full workflow works locally; public instance is a read-only showcase of recorded runs (no sandbox/LLM on the free host) |
| B2 Real frontend, backend, AI, data stores, external services (5) | `frontend/`, `backend/`, Postgres in `compose.prod.yaml`, Baseten | PARTIAL | Public link serves real UI + real API + seeded data store; model and sandbox only in the local deployment |
| B3 A3 feedback addressed; scope changes justified and agreed (3) | [`docs/d4/A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md) (point-by-point response to the reused A3 supervisor email, `docs/d4/evidence/`); scope evidence: `results/a4_retrieval/v1.1/summary.md`, `docs/d4/EVALUATION_REPORT.md` §3 | PARTIAL | Feedback addressed and scope change justified; no written supervisor approval of the scope change exists |
| B4 Robustness in use (4) | abstention, scope/test-literal checks, 409 on patch-hash mismatch, gateway retries (failure rate 0.0036), retriever fallback `TRACEFORGE_RETRIEVAL_FALLBACK=legacy`, Baseten budget cap | PARTIAL | Robustness suite not executed; runtime controls 3/10 (deterministic `final.decide()` planned) |

## C. Engineering and deployment (14)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| C1 Commits from every member; branches + PRs; structure (2) | `git log`: Rafique610 55, ruhank-dev 46, Muhammad Rafique 2; 2 merged PRs (traceability R18) | PARTIAL | No commits under Taha's name (pushes via Rafique610; attribution note in `docs/plans/TEAM_WORK_DISTRIBUTION.md`). PR workflow: owner accepted the risk (direct pushes to `main`, 2 Dec) |
| C2 Dockerfile per service + one-command Compose (3) | `backend/Dockerfile`, `frontend/Dockerfile`, `compose.prod.yaml` (db, api, web) | PARTIAL | Clean-clone `docker compose -f compose.prod.yaml up` not verified; embedding service (Ollama) is outside Compose (falls back to legacy retriever) |
| C3 Env config; no secrets in repo/history (2) | Pydantic `Settings`, `.env` ignored, `.env.example`; gitleaks audit (traceability §2, 2 Dec) | COMPLETE | Re-run gitleaks on the working tree before committing (new Baseten code reads `baseten_api` from `.env`) |
| C4 CI on every change; build/deploy where possible (3) | `.github/workflows/ci.yml`: ruff, pytest (not docker/e2e), alembic, frontend lint/vitest/build, contracts | PARTIAL | No image build/deploy job; no gitleaks job (WP2b); show a recent green run |
| C5 Public deployment incl. inference endpoints (2) | https://traceforge-sable.vercel.app, `docs/d4/DEPLOYMENT.md`, `vercel.json`, `api/index.py` | PARTIAL | App is public (Vercel Hobby, free); inference endpoint (Baseten) not called from the public instance |
| C6 Observability: model/prompt versions, latency, cost, errors (2) | gateway records latency, list-price USD, ok/error (`backend/traceforge/agent/gateway.py`, `baseten.py`, `runs/baseten_usage.jsonl`); prompt version in `agent/prompting.py`/`pipeline.py`; `results/d4/cost_latency.json` | PARTIAL | No dashboard (Langfuse/MLflow-style view); confirm tool calls and prompt version appear in the per-call log |

## D. Extensive AI evaluation (20) — details in `docs/d4/EVALUATION_REPORT.md`

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| D1 Held-out labelled set ≥100 per component, edge cases (3) | TF-A4 v1.1: 132 test (106 fault, 3 missing-evidence, 3 access-boundary, 10 runtime, 10 insufficient-evidence) + 20 dev; frozen sha256 `87b44426…` (`datasets/tf-a4/v1.1/README.md`) | COMPLETE | — |
| D2 Metrics per component in tables (3) | `docs/d4/RESULTS_TABLES.md`; `results/a4_retrieval/v1.1/summary.md`; `scripts/reproduce_main_tables.py` | COMPLETE | Commit; demo the re-run of one metric |
| D3 ≥2 alternatives, choice justified (4) | 4 retrieval methods × conditions A/B; single-component ablations; 2 rejected arms on dev; 2×2 with McNemar | PARTIAL | Retrieval comparison complete; end-to-end 2×2 incomplete (G0 123, L1 92, L0 48) and not significant |
| D4 Failures categorised, examples, fixes (2) | Report §4; `results/a4_ledger/failure_analysis/baseten_g1/` | COMPLETE | `retrieved_config` applied but not run on test; `final.decide()` wiring planned |
| D5 Out-of-scope, noisy, adversarial, injection; hallucination (3) | 40 inputs built (`datasets/tf-a4/robustness/inputs.jsonl`); control/edge results; validator rejections (45/132 case-runs) | NOT COMPLETE | Suite not executed (T6 empty); no measured hallucination rate yet |
| D6 ≥2 raters, agreement; LLM-judge checked (3) | None | NOT COMPLETE (owner decision) | Human evaluation with independent raters (rubric D6) was not conducted; no human ratings or agreement scores are reported. Generated diagnoses are instead checked automatically against injected-fault ground truth and by deterministic evidence-grounding validators, and every patch requires an engineer's hash-bound approve/reject review in the product. No LLM judge used. |
| D7 p50/p95 latency, cost/request, failure/fallback of deployed system (2) | `results/d4/cost_latency.json`: p50 3.27 s, p95 19.39 s, $0.000726/request, failure 0.0036, fallback 0 | PARTIAL | Measured on evaluation runs, not on a deployed system |

## E. Written work and evidence, R&D track (25)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| E1 Research question, contributions, related work (5) | `docs/d4/paper/TraceForge_Paper.pdf` (RQ, 3 contributions, 16 references with DOI/arXiv ids) | COMPLETE | References carried over from the verified A3 proposal list + 3 standard citations |
| E2 Reproducible method; datasets, baselines, metrics, ablations; ≥3 seeds/splits (6) | Report §1–3; ADR 0004 | PARTIAL | Replicates not run; no repeated end-to-end runs |
| E3 Mean ± SD, significance tests, limitations (5) | Bootstrap CIs, exact McNemar (T2, T5) | PARTIAL | No mean ± SD over repeated runs |
| E4 IEEE/LNCS template, 6–10 pp (4) | — | NOT COMPLETE | PDF not present yet |
| E5 Reproducibility package + script regenerating the main table (5) | `scripts/reproduce_main_tables.py`, `scripts/tfa4_d4_tables.py`, result files, frozen manifest | PARTIAL | Uncommitted; clean-clone regeneration not verified |
| E1–E5 Pure Product | — | N/A | Not our track |

## F. Shared documentation and pitch (10)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| F1 README: purpose, setup, Docker, tests, deployment link, status (1) | `README.md` (modified) | COMPLETE | Deployment link https://traceforge-sable.vercel.app |
| F2 Architecture: diagram, components, data model, AI vs deterministic (2) | `docs/ARCHITECTURE.md` (revised architecture, mermaid, safeguards) | PARTIAL | No explicit data-model section found; add it (incident/evidence/patch/review entities) |
| F3 AI card (2) | `docs/d4/AI_CARD.md` (4 components, operational figures, safeguards, risks) | COMPLETE | Update when D5 numbers arrive |
| F4 Pitch 8–10 slides + updated Lean Canvas (5) | `docs/d4/pitch/TraceForge_Pitch.pdf` (10 slides + Lean Canvas), `pitch.html` | COMPLETE | Rehearse to ~5 min |

## G. Demonstration and viva (11)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| G1 Live demo, ≥2 difficult/failure cases, every member presents (3) | Candidate failure cases: access boundary (3/3 abstain), scope rejection (tfa4-012), runtime control | NOT COMPLETE (future) | Deployed link available; demo itself is a future event, rehearse |
| G2 Individual viva (8 each) | `docs/guide/viva.md` | NOT COMPLETE (future) | Each member prepares own code + evaluation |

## H. Deductions

| Deduction | Risk | Evidence / mitigation |
|---|---|---|
| Thin API wrapper (−10) | Low | Graph/hybrid retrieval, sandbox verification, validators (`docs/ARCHITECTURE.md`) |
| AI used for deterministic work (−5) | Low–medium | Metrics/report deterministic; runtime-dependency routing is still decided by the LLM → wire `final.decide()` |
| Unverifiable results/references (−10) | **Medium** | Results reproducible by script but **uncommitted**; paper references not yet checked |
| Exposed secrets (−3) | Low | gitleaks clean on 2 Dec; re-run before commit |
| Missing AI tool declaration (−3) | None | `docs/d4/AI_TOOL_DECLARATION.md` |
| Low individual contribution | **Medium** (Taha) | No commits under Taha's name; attribution note in `TEAM_WORK_DISTRIBUTION.md` |

## I. Submission package (A4 §9)

| Item | Evidence | Status |
|---|---|---|
| Paper PDF + source | `docs/d4/paper/TraceForge_Paper.pdf`, source `paper.md`, `paper.html` | COMPLETE |
| Reproducibility package | `scripts/reproduce_main_tables.py` + results | PARTIAL (uncommitted) |
| README, architecture doc, AI card | `README.md`, `docs/ARCHITECTURE.md`, `docs/d4/AI_CARD.md` | PARTIAL (link, data model) |
| GitHub link with instructor access; deployed link | https://traceforge-sable.vercel.app | PARTIAL (instructor access to confirm) |
| Evaluation datasets and results | `datasets/tf-a4/v1.1/`, `results/a4_retrieval/v1.1/`, `results/a4_ledger/`, `results/d4/` | PARTIAL (uncommitted parts) |
| Pitch slides + Lean Canvas | `docs/d4/pitch/TraceForge_Pitch.pdf` | COMPLETE |
| AI tool declaration | `docs/d4/AI_TOOL_DECLARATION.md` | COMPLETE |

## J. Per-member tasks (ADR 0004 §7 work packages)

Claude is the independent reviewer and evaluator, not a team member; its packages are listed for completeness.

| Member | WP | Task | Status | Evidence / gap |
|---|---|---|---|---|
| Rafique | WP2b | gitleaks job in CI | NOT COMPLETE | No gitleaks step in `.github/workflows/ci.yml` |
| Rafique + Taha | WP5 | Build the whole dataset, fix rejected cases | COMPLETE | TF-A4 v1.1 frozen (132 + 20 dev), `datasets/tf-a4/v1.1/verify/` |
| Taha | WP4 | New lab service + passing suite | COMPLETE | `lab/billing` |
| Rafique | WP7 | Pure Graph ranker, Semantic baseline | COMPLETE | Graph/embedding rows in `results/a4_retrieval/v1.1/summary.md` |
| Rafique + Taha | WP8 | Final architecture in the real `investigate` path | COMPLETE | commit `d3ef0fd`; hybrid default in `compose.prod.yaml` (uncommitted change) |
| Rafique | WP10 | Scheduler / worker pool maintenance | COMPLETE | `5ccd811` |
| Rafique + Taha | WP16 | Benchmark plumbing | PARTIAL | Code-free control build was missing; minimal fix added by the evaluator (uncommitted, completion doc §3) |
| Rafique + Taha | WP12 (support) | Recruit, brief, collect two external raters | NOT COMPLETE (owner decision) | Human evaluation not conducted (decision of 5 Dec 2026) |
| Taha | WP13 | Security hardening, CI images, **public deployment** | PARTIAL | Public deployment done from the ruhank-dev session (not Taha's work); no image build in CI |
| Taha (lead), Rafique | WP14 | Paper, AI card, architecture doc, pitch, Lean Canvas, AI tool declaration | PARTIAL | AI card, declaration, pitch done; paper PDF done (6 pp); data model in `docs/ARCHITECTURE.md` revised section |
| Ruhan | WP17 | Review Claude's reports; freeze approval | COMPLETE (freeze) | v1.1 frozen on Ruhan's instruction |
| Ruhan | WP17 | Approve commit of the uncommitted D4 work | NOT COMPLETE | `git status` shows ~50 changed/untracked paths |
| Ruhan | WP17 | Decide spend of remaining $3.07 (robustness, replicates, 2×2 completion) | NOT COMPLETE | `results/a4_ledger/blockers.json` |
| Ruhan | WP17 / R16 | A3 feedback text, response doc, supervisor agreement | PARTIAL | Response doc written from the reused A3 email ([`A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md)); no written supervisor agreement to the scope change |
| Ruhan | WP17 | Experiment/testing sign-off; final submission | NOT COMPLETE | Pending this report and WP15 |
| Claude | WP6, WP9, WP11 | Case acceptance, retrieval experiment, pilot + 2×2 + failure analysis | PARTIAL | WP6/WP9 done; WP11 2×2 incomplete, replicates not run |
| Claude | WP12 | Robustness, hallucination, latency/cost | PARTIAL | Latency/cost done; robustness not run; human evaluation not conducted (owner decision) |
| Claude | WP15 | Final testing report | PARTIAL | `docs/d4/EVALUATION_REPORT.md` (this sprint); awaits sign-off |
| All | G1/G2 | Demo part + individual viva | NOT COMPLETE (future) | Rehearsal |
