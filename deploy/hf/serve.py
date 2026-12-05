"""Single-origin server for the Hugging Face Space: API under /api, built UI at /."""

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from traceforge.main import app as api

root = FastAPI(title="TraceForge showcase", docs_url=None, redoc_url=None, openapi_url=None)
root.mount("/api", api)
root.mount("/", StaticFiles(directory="/src/frontend/dist", html=True), name="ui")
