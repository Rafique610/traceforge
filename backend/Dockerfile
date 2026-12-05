# syntax=docker/dockerfile:1
# Stage 1: install locked runtime dependencies (no dev group).
FROM python:3.12-slim AS builder
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

# Stage 2: slim runtime, non-root.
FROM python:3.12-slim AS runtime
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /app
COPY --from=builder /app/.venv /app/.venv
COPY alembic.ini ./
COPY alembic ./alembic
COPY traceforge ./traceforge
USER app
EXPOSE 8000
# Migrate first (idempotent), then serve: a clean database becomes a working one on first start.
# TRACEFORGE_SHOWCASE_SEED=true: fill an empty database with recorded TF-A4 runs (no LLM, no sandbox).
CMD ["sh", "-c", "alembic upgrade head && if [ \"$TRACEFORGE_SHOWCASE_SEED\" = true ]; then python -m traceforge.showcase_seed; fi && exec uvicorn traceforge.main:app --host 0.0.0.0 --port 8000"]
