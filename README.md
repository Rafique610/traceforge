# TraceForge

*Trace the failure. Forge the fix.*

TraceForge diagnoses reproducible failures in Dockerized Python services, links runtime evidence (logs, health, effective config, tracebacks) to the exact source code and configuration keys, proposes a minimal code or config patch, and checks it against independent tests in an isolated sandbox. Every patch goes to an engineer for approve/reject review; nothing is deployed automatically.

AI-4009 Generative AI semester project (FAST-NUCES), R&D Product track.

## Current status (A4 final)

- **Architecture:** revised, evidence-anchored single agent: semantic anchors (local jina-code embeddings via Ollama) + graph-guided retrieval + hierarchical narrowing + evidence ranking, then LLM diagnosis/abstention and scoped patching (zai-org/GLM-5.3-Flash on Baseten). See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md), section "Revised architecture".
- **Hierarchy and history:** a layered repository hierarchy (Repository, Service, Package, File, Class, Function, Variable / configuration key) as an interactive 3D view and a 2D layer view from the same real code-graph data; saved investigations can be drawn on it. Reinvestigate runs a new incident in a fresh disposable working copy (inspectable, deletable); the original, the dataset and the frozen results are never modified (ADR 0006).
- **Repair fixes after the forensic report (6-7 Dec 2026, opt-in RC2 condition):** nine fixes (`backend/traceforge/agent/repair_v2.py`) run once on all 132 test cases: **85/106 ordinary cases verified** (21 gained, 3 lost against the final run), controls 16/26 as before. Main run is one pass over the test split (not a held-out estimate: the fixes were designed from failures on these same cases; not ablated); 20 stratified cases repeated three times gave 10, 11 and 10 of 13 ordinary verified, and the 12 dev incidents gave 10/11. The frozen final result above (67/106) is unchanged. Details: `docs/d4/REPAIR_FORENSICS.md`, `docs/d4/EVALUATION_REPORT.md` sections 2.4 and 2.5.
- **Final benchmark (6 Dec 2026, one run, frozen 106-case split):** G1 + retrieved-config grounding + declared config scope + attempt recovery verified **67/106 repairs (63.2%)**, up from the previous best 66/106 (62.3%): +1 case, +0.9 percentage points, not statistically significant (exact McNemar p = 1.0). **The 85/106 (80%) target was not reached.** 86/106 diagnoses were correct (kept separate from verified repair); all 92 generated patches stayed within the patch limits; controls and edge cases 16/26 (previous best 14/26). Recovery events fired in 19 cases and 4 of them verified, but the same run also lost 6 previously verified cases, so the net effect cannot be separated from run-to-run variation. The run used 590 provider requests and $0.55; all benchmark spending to date is $4.57 of the $5.00 credit ($0.43 left). Details: [`docs/d4/EVALUATION_REPORT.md`](docs/d4/EVALUATION_REPORT.md), [`results/a4_ledger/revised/final_run.json`](results/a4_ledger/revised/final_run.json).
- **Evaluation:** frozen TF-A4 v1.1 benchmark, 132 cases (106 repairable faults + 26 controls/edge cases). Full architecture (G1): 51/106 verified repairs, 57/106 correct diagnoses. Earlier measured steps: retrieved-config grounding + declared scope 66/106; opt-in permission requests (a human approves access beyond the incident evidence; ADR 0005) 62/106 with a declared approve-safe policy (p = 0.061 vs G1, not significant). All earlier results are kept unchanged. Human evaluation (rubric D6): two raters independently rated 15 outputs (trust Cohen's kappa 0.73; weighted kappa 0.80 to 0.83; small sample, authors as raters, no LLM judge); see `docs/d4/D6_REVIEW.md`. Generated diagnoses are instead checked automatically against injected-fault ground truth and by deterministic evidence-grounding validators, and every patch requires an engineer's hash-bound approve/reject review in the product.
- **D4 deliverables** (`docs/d4/`): [AI card](docs/d4/AI_CARD.md), [AI tool declaration](docs/d4/AI_TOOL_DECLARATION.md), [results tables](docs/d4/RESULTS_TABLES.md), [evaluation report](docs/d4/EVALUATION_REPORT.md), [A3 feedback response](docs/d4/A3_FEEDBACK_RESPONSE.md), [paper](docs/d4/paper/), [pitch](docs/d4/pitch/TraceForge_Pitch.pdf).
- **Reproduce the main results** (from saved run records, no model calls): `python scripts/reproduce_main_tables.py`; the full list of commands, including the RC2 report and the D6 agreement recompute (`python scripts/tfa4_d6_agreement.py`), is in [REPRODUCE.md](REPRODUCE.md)
- **Public deployment:** https://traceforge-sable.vercel.app (free Vercel Hobby; read-only showcase of real recorded TF-A4 runs; its Experiments > Results tab and home page lead with RC2 85/106 versus frozen RC1 67/106, the three-run and dev-split checks and the D6 round-2 agreement; the full live workflow runs locally, see [docs/d4/DEPLOYMENT.md](docs/d4/DEPLOYMENT.md)).

Architecture diagrams (plain-language, technical, design reasoning and one page per module): [`docs/architecture/traceforge-architecture.drawio`](docs/architecture/traceforge-architecture.drawio), open at https://app.diagrams.net.

Older history: [`docs/DEV_LOG.md`](docs/DEV_LOG.md); newcomer guide: [`docs/guide/TraceForge-Explained.md`](docs/guide/TraceForge-Explained.md).

## Run the whole system with Docker

```powershell
Copy-Item .env.example .env   # fill in TRACEFORGE_DB_NAME, _USER, _PASSWORD (never commit .env)
docker compose -f compose.prod.yaml up -d --build
```

Verified from a clean clone on 6 Dec 2026 (all three services healthy) and on every push by the CI `compose` job. If an older `db-data` volume from a previous run has a different password, run `docker compose -f compose.prod.yaml down -v` first.

This starts Postgres, the API and the web UI (http://localhost:8080, or `TRACEFORGE_WEB_PORT`). Retrieval defaults to `TRACEFORGE_RETRIEVAL=hybrid`, which needs Ollama with the embedding model reachable at `TRACEFORGE_OLLAMA_BASE_URL` (default `http://host.docker.internal:11434`); if it is not reachable the API falls back to the legacy BM25+graph retriever (`TRACEFORGE_RETRIEVAL_FALLBACK=legacy`).

## Team contributions

Muhammad Ruhan Kamran (23I-0062), Muhammad Rafique (23I-0747), Taha Ahmed (23I-0532); supervisor Sir Akhtar Jamil; track R&D Product.

- **Ruhan:** project lead and final submission; created the final architecture (semantic anchors, graph-guided retrieval, hierarchical narrowing, evidence ranking, abstention); optimization (declared config scope, permission requests, TOML graph, multi-target diagnosis, attempt recovery, cost and rate-limit control, layered repository explorer, reinvestigation); testing (test suites, evaluation runs including the final benchmark, robustness, freeze approval and sign-off); incident API, gateway, pipeline agent, repair loop, review, GitHub intake, reviewer UI, experiment runner.
- **Rafique:** built the entire TF-A4 dataset (lab services, fault injection, Docker setups, gold labels, visible and hidden tests, manifests, provenance, the frozen v1.1 split, correction of rejected cases); sandbox, evidence collector, code graph, retrieval baselines, metrics and statistics, benchmark plumbing, security tests, repository ownership.
- **Taha:** retrieval integration and hierarchical narrowing, evidence display in the UI, benchmark condition switches and jobs-file generator, security hardening, container images, CI and public deployment, paper lead, AI card, architecture document, pitch and Lean Canvas, AI tool declaration, and the Assignment 3 evaluation tooling (metrics, rule-based baseline, failure analysis, statistics, model sensitivity, BugsInPy subset, UI polish).

AI assistance (Claude Code) is declared in [`docs/d4/AI_TOOL_DECLARATION.md`](docs/d4/AI_TOOL_DECLARATION.md).

## Model providers and rate limits

All reported results use **Baseten** (`zai-org/GLM-5.3-Flash`; account limit 15 requests/min and 100,000 tokens/min, held at 14 and 95,000 by a shared limiter; $4.5665 of the $5.00 credit). **AxForge** (2 requests/min, 3M-token free allowance) and **BeatAPI** (free tier, about 1 request/min) were used only for early development and a superseded first G1 attempt; the local **Ollama** model `jina-embeddings-v2-base-code` supplies the embeddings. Full table: [`docs/d4/AI_CARD.md`](docs/d4/AI_CARD.md).

## Running the earlier RC1 evaluation (legacy, pre-A4)

One replicate stage per invocation, from the repo root: `bash scripts/final_eval.sh K [CASES_FILE]` (K = replicate index; order L0, G0, then L1/G1 from the shared diagnosis; halts at the first failure, never retries). Two-key job scheduling: `python scripts/parallel_eval.py --jobs jobs.json` (see `docs/research/dual-key-operations.md`). BeatAPI multi-account pool (up to six owner-authorised accounts, keys in the git-ignored `.env`): `python scripts/parallel_eval.py --provider beatapi --slots worker_1,worker_2 --jobs jobs.json`; real-account pacing/throughput check: `python scripts/beatapi_pool_check.py --accounts worker_1 --calls 10 --interval 62` (ADR 0004 §6.5). These make real provider requests and spend a limited token allowance: run only with the owner's approval. Usage report (from `backend/`): `python -m traceforge.evaluation.usage_report`.

## Tests and Docker

- Backend: `task test` (or `cd backend; .venv/Scripts/python.exe -m pytest`); lint with `task lint`. CI (`.github/workflows/ci.yml`) runs ruff + pytest (excluding docker/e2e), frontend lint/test/build, a contract-schema drift check and image builds, offline with no provider keys.
- Frontend: `task web:test`, `task web:build`.
- Docker: `docker compose up -d --wait db` starts Postgres for development (`compose.yaml`); `compose.prod.yaml` runs db + api + web (the API container runs `alembic upgrade head` on start).

## Setup (Windows, PowerShell)

Needs: [uv](https://docs.astral.sh/uv/), [Task](https://taskfile.dev) (`winget install Task.Task`), Docker Desktop.

```powershell
git clone https://github.com/Rafique610/traceforge.git
cd traceforge
Copy-Item .env.example .env   # then fill in TRACEFORGE_DB_NAME, _USER, _PASSWORD
task dev                      # starts Postgres, then the API on http://localhost:8000
```

If port 5432 is already taken on your laptop, set `TRACEFORGE_DB_PORT` in `.env` to another port (e.g. `5433`).

Check it works: open http://localhost:8000/docs, expand `GET /health`, click *Try it out* → *Execute*. You should see `{"status":"ok","db":"up","version":"0.1.0"}`. Stop the database (`task db:down`) and run it again: it shows `"degraded"` / `"down"` instead of crashing.

## Commands

| Command | What it does |
|---|---|
| `task dev` | Start Postgres, then the API with auto-reload |
| `task db:up` / `task db:down` | Start / stop Postgres only (data is kept) |
| `task test` | Run backend tests (the DB-up health test is skipped if Postgres isn't running) |
| `task lint` | ruff lint + format check |
| `task fmt` | Auto-fix lint and format |
| `task db:migrate` | Apply Alembic migrations |
| `task db:revision NAME=...` | Create a migration from model changes |
| `task contracts:schema` | Regenerate JSON Schema for the contracts |
| `task lab:suite SERVICE=billing` | A lab service's clean suite 3x in the sandbox (Docker); PASS only if green and identical |
| `task lab:billing:up` / `task lab:billing:down` | Start / stop the third lab service, `billing` (usage metering and invoicing, port 8200) with its own Postgres. Copy `lab/billing/.env.example` to `lab/billing/.env` first. Contract: `lab/billing/CONTRACT.md` |
| `task case:verify CASE=<id>` | TF-A4 builder check of one case: record, leak scan, patch policy, then 3x red/green runs in the sandbox (Docker). `-- --fill` writes the derived fields, `-- --static` skips the sandbox (not a verification). Exit 0 PASS, 1 FAIL, 2 BLOCKED. How to add a case: `datasets/tf-a4/README.md` |
| `task case:coverage` | TF-A4 duplicate/reuse rules and quota shortfalls; `-- --write` saves the design matrix and candidate manifests, `-- --require-quotas` fails on shortfalls |
| `task spike:retrieval` | Rerun the P0-S06 retrieval spike (needs ripgrep: `winget install BurntSushi.ripgrep.MSVC`); results in `docs/research/limits-report.md` |
| `task bench:retrieval SUITE=both` | P5-S06 retrieval benchmark, RET-L vs RET-G, zero tokens. Needs the pinned clones (`benchmarks/retrieval/README.md`) and dev bundles (`python -m traceforge.agent.lab_collect`); writes `results/retrieval/<run_id>/` |
| `task llm:smoke PROVIDER=ollama` | One tool-call round trip through the gateway, then a cache-hit check |
| `task agent:run CASE=all CONDITION=G0` | Run the pipeline agent on the sample cases (needs a model; see `.env.example`) |

## Frontend

Vite + React + TypeScript in `frontend/` (pnpm; CI uses `pnpm-lock.yaml`). Needs Node LTS and pnpm (`corepack enable`, or `npm i -g pnpm` if that needs admin). A machine with only npm can run the same scripts, but the lockfile is pnpm's.

```powershell
pnpm --dir frontend install
task dev        # API on :8000 (in one terminal)
task web        # UI on http://localhost:5173, /api is proxied to :8000
task web:test   # Vitest
task web:build  # type check + production build
```

The header badge shows "API ok", "API degraded" (database down) or "API unreachable", straight from `/health`. `VITE_API_URL` overrides the API base.

## Incidents API and the Investigate flow

`/docs` lists `POST /incidents`, `GET /incidents`, `GET /incidents/{id}`, `/events` and `/evidence`. Incident states are guarded; an illegal move returns 409. Apply the migration with `task db:migrate` (needs Postgres: `task db:up`).

**Investigate (added 2026-11-25).** `POST /incidents/{id}/investigate` starts a background investigation (diagnosis, repair loop, report) and returns 202; the reviewer UI's **Investigate** button calls it and polls the incident until its state changes. Responses: 404 unknown incident, 409 incident not in a startable state, 422 case not in the manifest, 503 when it cannot run. To use it:

1. Set `TRACEFORGE_MANIFEST` in `.env` to the case manifest (for example `datasets/manifests/dev.json`) and set a model provider key and provider (see `.env.example`; AxForge uses `TRACEFORGE_AXFORGE_API_KEY`). Never commit `.env`.
2. Start Postgres, the lab and the sandbox prerequisites (Docker), then `task dev` and `task web`.
3. Create an incident for a manifest case, open it in the UI and press Investigate.

With no manifest or provider key the API answers 503 and the UI says that no model provider is configured. **Status:** tested with a fake gateway and component tests only; the default real-sandbox path has not been run live against a real provider, and it spends provider tokens when it does.

## Layout

```
backend/traceforge/     one folder per feature (health/, contracts/, ...); main.py only wires routers
backend/tests/          pytest
frontend/               reviewer UI (Vite + React + TypeScript)
lab/, datasets/         victim lab services, generated cases, frozen manifests
scripts/                final-evaluation and scheduler scripts
results/, runs/         evaluation outputs, ledgers, logs (data, not code)
backend/alembic/        migrations (URL comes from Settings, never from alembic.ini)
compose.yaml            Postgres for the app
docs/                   rules, project facts, the execution plan
```

## Shared contracts

`backend/traceforge/contracts/` holds the five data shapes the two tracks exchange: `CaseManifest`, `EvidenceBundle`, `ContextBundle`, `TestRunRequest`/`TestRunResult`, `AgentRunRecord`. `contracts/samples/` has three realistic samples per contract (a distance-1 config case, a code case, an abstain case), so each side can build against them before the real producer exists. JSON Schema is in `contracts/schema/`. `TfA4Case` (ADR 0004) extends `CaseManifest` with the A4 per-case record; `CaseManifest.service` accepts any `lab/<service>` name. The 20-case dev set TF-A4-dev (`datasets/cases/tfa4-dev-*`, manifest `datasets/manifests/tf-a4-dev.json`) is for tuning and the pilot only; its results are never reported.

### Changing a contract
- A contract change is its own small PR that touches only `contracts/` (and its samples and schema), merged before any work that needs it.
- Within a phase, changes are additive only (new optional fields). Renames and removals wait for a phase boundary.
- Update the samples and run `task contracts:schema` and `task test` in the same PR; tell the other member the same day.
- Paths inside contracts are repo-relative POSIX strings (`lab/worker/queue.py`), never absolute or Windows paths.
