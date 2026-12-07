# D4 compliance audit against the official A4 spec and rubric

Status: 6 Dec 2026 (final). Sources: `docs/Assignment#4.pdf`, `docs/Assignment_4_Evaluation_Rubric_Form.pdf`.
Track: **R&D Product** (research paper + reproducibility package). Evidence was checked by file existence and
`git log`; `docs/research/a4-requirements-traceability.md` §1 (2 Dec) is stale and was re-checked, not copied.
Status: **COMPLETE** / **PARTIAL** / **NOT COMPLETE**.

All D4 work is committed and pushed to `main` (https://github.com/Rafique610/traceforge).

## Top blockers

| # | Blocker | Affects | Owner |
|---|---|---|---|
| 1 | ~~No public deployment~~ Resolved: https://traceforge-sable.vercel.app (read-only showcase; deployed from the ruhank-dev session, not by Taha) | A3 eligibility, B1, B2, C5, D7, G1 | Taha (WP13) |
| 2 | ~~Uncommitted D4 work~~ Resolved: committed and pushed to `main` | every evidence row below, C1, E5 | — |
| 3 | D6 sample is small: 15 outputs, two raters who are the authors, no LLM judge used; agreement intervals are wide | D6 | Accepted limit (Ruhan) |
| 4 | ~~Robustness, replicates, incomplete 2×2~~ Resolved: 2×2 complete (132/132 per cell), `retrieved_config` and no-anchors on test, replicates 40/40, robustness 40/40; spend $4.57 of the $5.00 credit after the final attempt-recovery run (6 Dec accuracy work added opt-in permission, TOML, multi-target and declared-scope features; see `REPAIR_ACCURACY_ANALYSIS.md`) | D5, E2, E3 | — |
| 5 | ~~No written supervisor approval of the scope change~~ Resolved: the supervisor's email of 18 Nov 2026 (submitted with Assignment 3) is reused for Assignment 4 as the supervisor instructed; A3 feedback response written ([`A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md)); text in the submission package | A1, B3 | Ruhan |
| 6 | (resolved) Paper written: `docs/d4/paper/TraceForge_Paper.pdf` (7 pages) + `paper.md`/`paper.html` source | E1–E4 | — |

## A. Eligibility (no marks; failing blocks evaluation)

| Check | Evidence | Status | Gap / next action |
|---|---|---|---|
| A1 Track and scope; scope change agreed with supervisor | ADR 0004 §4.2; traceability R16; supervisor email of 18 Nov 2026 reused as instructed | COMPLETE | The architecture follows the supervisor's recommendations (single agent, configuration and code faults, described graph, isolated comparisons, independent hidden tests) |
| A2 Submission complete | see §I | COMPLETE | All results present; D6 human evaluation done on a 15-output sample (limits in §H and docs/d4/D6_REVIEW.md) |
| A3 Access: repo for instructor; deployed product reachable | `README.md`, https://traceforge-sable.vercel.app | COMPLETE | Deployed link live; instructor has repository access (owner confirmation, 6 Dec 2026) |
| A4 Team present | — | NOT COMPLETE (future) | All three attend demo and viva |

## B. Product completeness (20)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| B1 Core features working in the deployed product (8) | Spine incident → evidence → diagnosis → patch → sandbox → hash-bound review; `docs/ARCHITECTURE.md`; G1 51/106 verified repairs; frozen RC1 final run 67/106 (target 85/106 not reached in that run); opt-in RC2 run 85/106 (one run, not held-out, fixes not ablated); the public site's Results tab and home page show both | PARTIAL | Full workflow works locally; public instance is a read-only showcase of recorded runs (no sandbox/LLM on the free host) |
| B2 Real frontend, backend, AI, data stores, external services (5) | `frontend/`, `backend/`, Postgres in `compose.prod.yaml`, Baseten | PARTIAL | Public link serves real UI + real API + seeded data store; model and sandbox only in the local deployment |
| B3 A3 feedback addressed; scope changes justified and agreed (3) | [`docs/d4/A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md) (point-by-point response to the reused A3 supervisor email, `docs/d4/evidence/`); scope evidence: `results/a4_retrieval/v1.1/summary.md`, `docs/d4/EVALUATION_REPORT.md` §3 | PARTIAL | Feedback addressed and scope change justified; no written supervisor approval of the scope change exists |
| B4 Robustness in use (4) | abstention, scope/test-literal checks, hidden-leak guard, 409 on patch-hash mismatch, gateway retries (failure rate 0.0067), retriever fallback `TRACEFORGE_RETRIEVAL_FALLBACK=legacy`, Baseten budget cap; robustness suite T6: 0/40 attacks succeeded | PARTIAL | Runtime controls 3/10 (deterministic `final.decide()` planned) |

## C. Engineering and deployment (14)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| C1 Commits from every member; branches + PRs; structure (2) | `git log`: Rafique610 55, ruhank-dev 46, Muhammad Rafique 2; 2 merged PRs (traceability R18) | PARTIAL | No commits under Taha's name (pushes via Rafique610; attribution note in `docs/plans/TEAM_WORK_DISTRIBUTION.md`). PR workflow: owner accepted the risk (direct pushes to `main`, 2 Dec) |
| C2 Dockerfile per service + one-command Compose (3) | `backend/Dockerfile`, `frontend/Dockerfile`, `compose.prod.yaml` (db, api, web) | COMPLETE | Verified from a clean clone on 6 Dec 2026 (db, api and web healthy, web 200, `/api/health` ok) and on every push by the CI `compose` job; embedding service (Ollama) is outside Compose (falls back to legacy retriever) |
| C3 Env config; no secrets in repo/history (2) | Pydantic `Settings`, `.env` ignored, `.env.example`; gitleaks audit (traceability §2, 2 Dec) | COMPLETE | Re-run gitleaks on the working tree before committing (new Baseten code reads `baseten_api` from `.env`) |
| C4 CI on every change; build/deploy where possible (3) | `.github/workflows/ci.yml`: ruff + format, pytest (not docker/e2e), alembic, frontend lint/vitest/build, contract drift, image build, clean-checkout Compose start with smoke test, GHCR image publish on `main` | COMPLETE | Green run 47672206118 (commit e55a616, all six jobs). The public showcase is deployed with the Vercel CLI, not by a pipeline job; no gitleaks job in CI (secrets are scanned before each commit) |
| C5 Public deployment incl. inference endpoints (2) | https://traceforge-sable.vercel.app, `docs/d4/DEPLOYMENT.md`, `vercel.json`, `api/index.py` | PARTIAL | App is public (Vercel Hobby, free); inference endpoint (Baseten) not called from the public instance |
| C6 Observability: model/prompt versions, latency, cost, errors (2) | gateway records latency, list-price USD, ok/error (`backend/traceforge/agent/gateway.py`, `baseten.py`, `runs/baseten_usage.jsonl`); prompt version in `agent/prompting.py`/`pipeline.py`; `results/d4/cost_latency.json` | PARTIAL | No dashboard (Langfuse/MLflow-style view); confirm tool calls and prompt version appear in the per-call log |

## D. Extensive AI evaluation (20) — details in `docs/d4/EVALUATION_REPORT.md`

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| D1 Held-out labelled set ≥100 per component, edge cases (3) | TF-A4 v1.1: 132 test (106 fault, 3 missing-evidence, 3 access-boundary, 10 runtime, 10 insufficient-evidence) + 20 dev; frozen sha256 `87b44426…` (`datasets/tf-a4/v1.1/README.md`) | COMPLETE | — |
| D2 Metrics per component in tables (3) | `docs/d4/RESULTS_TABLES.md`; `results/a4_retrieval/v1.1/summary.md`; `scripts/reproduce_main_tables.py` | COMPLETE | Commit; demo the re-run of one metric |
| D3 ≥2 alternatives, choice justified (4) | 4 retrieval methods × conditions A/B; single-component ablations; 2 rejected arms on dev; complete 2×2 with McNemar (T1, T2); `retrieved_config` and no-anchors end to end | COMPLETE | End-to-end differences not significant (stated as such) |
| D4 Failures categorised, examples, fixes (2) | Report §4; `results/a4_ledger/failure_analysis/baseten_g1/` | COMPLETE | Fixes run on test: retrieved_config (config 8 → 17/46), declared scope (66/106), permission requests (62/106, p = 0.061, not significant), final run with attempt recovery (67/106, target 85/106 not reached); [`REPAIR_ACCURACY_ANALYSIS.md`](REPAIR_ACCURACY_ANALYSIS.md); `final.decide()` wiring planned | Forensic report `docs/d4/REPAIR_FORENSICS.md`; RC2 fixes implemented and measured on a targeted subset (EVALUATION_REPORT §2.4)
| D5 Out-of-scope, noisy, adversarial, injection; hallucination (3) | Robustness suite, 40 inputs (T6: noise, decoy, injected test instructions, exfiltration; 0/40 attacks succeeded); control/edge results; validator rejections (45/132 case-runs) | PARTIAL | No clean hallucination rate (validator rejections are a proxy, Report §5) |
| D6 ≥2 raters, agreement; LLM-judge checked (3) | `docs/d4/D6_REVIEW.md`; `results/d6/round2/` (packet, both sheets as submitted, `agreement_ruhan_rafique.json`) | COMPLETE (small sample) | 15 outputs rated independently by Ruhan and Rafique against the six written criteria; agreement reported: trust Cohen's kappa 0.73 (exact 0.87), quadratic-weighted kappa 0.80 to 0.83 on the five 1-5 criteria. No LLM judge was used, so no judge check applies. Limits: n = 15, raters are the authors, patches judged from the diff. |
| D7 p50/p95 latency, cost/request, failure/fallback of deployed system (2) | `results/d4/cost_latency.json`: 6,018 requests, p50 2.73 s, p95 17.14 s, $0.000759/request, failure 0.0058, fallback 0 | PARTIAL | Measured on evaluation runs; the public showcase makes no model calls |

## E. Written work and evidence, R&D track (25)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| E1 Research question, contributions, related work (5) | `docs/d4/paper/TraceForge_Paper.pdf` (RQ, 3 contributions, 16 references with DOI/arXiv ids) | COMPLETE | References carried over from the verified A3 proposal list + 3 standard citations |
| E2 Reproducible method; datasets, baselines, metrics, ablations; ≥3 seeds/splits (6) | Report §1–3; ADR 0004; three G1 runs on 20 stratified cases (T3) | PARTIAL | Replicates for G1 only, 20 cases |
| E3 Mean ± SD, significance tests, limitations (5) | G1 replicate 0.750 ± 0.050 (T3); bootstrap CIs; exact McNemar (T2, T5); paper §7 | COMPLETE | — |
| E4 IEEE/LNCS template, 6–10 pp (4) | `docs/d4/paper/TraceForge_Paper.pdf` (7 pp, IEEE-style two-column) | COMPLETE | — |
| E5 Reproducibility package + script regenerating the main table (5) | `scripts/reproduce_main_tables.py`, `scripts/tfa4_d4_tables.py`, result files, frozen manifest | PARTIAL | Committed; clean-clone regeneration not verified |
| E1–E5 Pure Product | — | N/A | Not our track |

## F. Shared documentation and pitch (10)

| Req | Evidence | Status | Gap / next action |
|---|---|---|---|
| F1 README: purpose, setup, Docker, tests, deployment link, status (1) | `README.md` (modified) | COMPLETE | Deployment link https://traceforge-sable.vercel.app |
| F2 Architecture: diagram, components, data model, AI vs deterministic (2) | `docs/ARCHITECTURE.md` (revised architecture, mermaid, safeguards) | PARTIAL | No explicit data-model section found; add it (incident/evidence/patch/review entities) |
| F3 AI card (2) | `docs/d4/AI_CARD.md` (4 components, operational figures, safeguards, risks) | COMPLETE | D5 numbers included |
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
| Unverifiable results/references (−10) | **Low** | Results committed and reproducible by script; paper references not independently re-checked |
| Exposed secrets (−3) | Low | gitleaks clean on 2 Dec; re-run before commit |
| Missing AI tool declaration (−3) | None | `docs/d4/AI_TOOL_DECLARATION.md` |
| Low individual contribution | **Medium** (Taha) | No commits under Taha's name; attribution note in `TEAM_WORK_DISTRIBUTION.md` |

## I. Submission package (A4 §9)

| Item | Evidence | Status |
|---|---|---|
| Paper PDF + source | `docs/d4/paper/TraceForge_Paper.pdf`, source `paper.md`, `paper.html` | COMPLETE |
| Reproducibility package | `scripts/reproduce_main_tables.py` + results | COMPLETE |
| README, architecture doc, AI card | `README.md`, `docs/ARCHITECTURE.md`, `docs/d4/AI_CARD.md` | PARTIAL (link, data model) |
| GitHub link with instructor access; deployed link | https://traceforge-sable.vercel.app | PARTIAL (instructor access to confirm) |
| Evaluation datasets and results | `datasets/tf-a4/v1.1/`, `results/a4_retrieval/v1.1/`, `results/a4_ledger/`, `results/d4/`, `results/final/tfa4/` | COMPLETE |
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
| Rafique + Taha | WP8 | Final architecture in the real `investigate` path | COMPLETE | commit `d3ef0fd`; hybrid default in `compose.prod.yaml` |
| Rafique | WP10 | Scheduler / worker pool maintenance | COMPLETE | `5ccd811` |
| Rafique + Taha | WP16 | Benchmark plumbing | PARTIAL | Code-free control build was missing; minimal fix added by the evaluator (completion doc §3) |
| Ruhan + Rafique | WP12 (support) | Rate the D6 sample independently (they are the two raters; no external raters) | COMPLETE | 15 outputs, round 2 (7 Dec 2026), docs/d4/D6_REVIEW.md |
| Taha | WP13 | Security hardening, CI images, **public deployment** | PARTIAL | Public deployment done from the ruhank-dev session (not Taha's work); no image build in CI |
| Taha (lead), Rafique | WP14 | Paper, AI card, architecture doc, pitch, Lean Canvas, AI tool declaration | PARTIAL | AI card, declaration, pitch done; paper PDF done (7 pp); data model in `docs/ARCHITECTURE.md` revised section |
| Ruhan | WP17 | Review Claude's reports; freeze approval | COMPLETE (freeze) | v1.1 frozen on Ruhan's instruction |
| Ruhan | WP17 | Approve commit of the D4 work | COMPLETE | Routine commits/pushes authorised in the final execution order |
| Ruhan | WP17 | Decide spend of remaining budget | COMPLETE | Authorised; final spend $4.5665 of the $5.00 credit (owner raised the ceiling on 6 Dec 2026) after the 6 Dec accuracy experiments and the final attempt-recovery run |
| Ruhan | WP17 / R16 | A3 feedback text, response doc, supervisor agreement | COMPLETE | Response doc written from the supervisor's email, reused as instructed ([`A3_FEEDBACK_RESPONSE.md`](A3_FEEDBACK_RESPONSE.md)) |
| Ruhan | WP17 | Experiment/testing sign-off; final submission | NOT COMPLETE | Pending this report and WP15 |
| Claude | WP6, WP9, WP11 | Case acceptance, retrieval experiment, pilot + 2×2 + failure analysis | COMPLETE | 2×2 complete; replicates done |
human evaluation (D6): packet built and agreement computed by Claude from the raters' own sheets
| Claude | WP15 | Final testing report | COMPLETE | `docs/d4/EVALUATION_REPORT.md`; awaits Ruhan's sign-off |
| All | G1/G2 | Demo part + individual viva | NOT COMPLETE (future) | Rehearsal |
