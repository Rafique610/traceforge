# Hugging Face Spaces (Docker SDK, free CPU tier, no payment method): one container with
# Postgres + FastAPI API (/api) + the built reviewer UI (/). Read-only showcase of REAL recorded
# TF-A4 investigations (no sandbox, no model key on a free host). See docs/d4/DEPLOYMENT.md.
FROM node:22-slim AS web
RUN apt-get update && apt-get install -y --no-install-recommends git ca-certificates && rm -rf /var/lib/apt/lists/*
ARG REF=main
RUN git clone --depth 1 --branch ${REF} https://github.com/Rafique610/traceforge /src
WORKDIR /src/frontend
RUN corepack enable && pnpm install --frozen-lockfile && VITE_API_URL=/api pnpm build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends postgresql && rm -rf /var/lib/apt/lists/* \
 && useradd -m -u 1000 user
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
COPY --from=web --chown=user /src/backend /src/backend
COPY --from=web --chown=user /src/deploy /src/deploy
COPY --from=web --chown=user /src/frontend/dist /src/frontend/dist
USER user
WORKDIR /src/backend
ENV UV_PYTHON_DOWNLOADS=never PATH="/src/backend/.venv/bin:$PATH" PYTHONUNBUFFERED=1 \
    TRACEFORGE_ENV=prod TRACEFORGE_SHOWCASE_MODE=true TRACEFORGE_SHOWCASE_SEED=true \
    TRACEFORGE_DB_HOST=127.0.0.1 TRACEFORGE_DB_PORT=5432 TRACEFORGE_DB_USER=traceforge \
    TRACEFORGE_DB_NAME=traceforge TRACEFORGE_DB_PASSWORD=local-trust-only
RUN uv sync --frozen --no-dev
EXPOSE 7860
CMD ["bash", "/src/deploy/hf/start.sh"]
