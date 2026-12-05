# Deployment (D4, rubric C2/C5)

## Public deployment (free): Render Blueprint `render.yaml`

| Service | Render type (free plan) | What it runs |
|---|---|---|
| `traceforge-db` | Postgres (free; expires 30 days after creation, enough for the evaluation period) | incidents, evidence, audit events, reports, reviews, engineer guidance |
| `traceforge-api` | Web service, Docker (`backend/Dockerfile`) | FastAPI; on start: `alembic upgrade head`, then the showcase seed, then uvicorn |
| `traceforge-web` | Static site (`frontend/`, `pnpm build`) | Reviewer UI, calling the API at `VITE_API_URL` |

Chosen over the alternatives: Render's free tier hosts a Docker backend, a managed Postgres and a static frontend from one blueprint, with no payment method. Fly.io and Railway need a card or trial credit. Vercel and Netlify host only the frontend. Hugging Face Spaces runs one container, so it has no managed Postgres.

**What the public instance can and cannot do (honest scope).** Free hosts give no Docker-in-Docker (needed by the sandbox), no Ollama embedding server, and we store no model key there. The public instance therefore runs in **read-only showcase mode** (`TRACEFORGE_SHOWCASE_MODE=true`, non-GET requests return 403). It is seeded (`TRACEFORGE_SHOWCASE_SEED=true`, `python -m traceforge.showcase_seed`) with **real recorded investigations** from the TF-A4 v1.1 evaluation (G1, Baseten GLM-5.3-Flash). The seed contains no hidden-test material. The full live workflow runs locally with one command:

```bash
cp .env.example .env   # fill DB credentials and baseten_api
docker compose -f compose.prod.yaml up -d --build
ollama serve           # embeddings for hybrid retrieval (falls back to legacy retrieval if absent)
```

Free-tier behaviour: services sleep after 15 minutes idle, and the first request takes about 30–60 s.

## Deploy / redeploy
1. Render dashboard → New → Blueprint → connect the GitHub repository → select `render.yaml` → Apply.
2. Health check: `GET https://traceforge-api.onrender.com/health` returns `{"status":"ok","db":"up",...}`.
3. UI: `https://traceforge-web.onrender.com`.
No secret is stored in the repository. Database credentials are injected by Render from the managed database.
