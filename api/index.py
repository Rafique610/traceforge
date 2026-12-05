"""Vercel serverless entrypoint for the public read-only showcase (free Hobby plan, no card).

Same app as deploy/hf/serve.py, but the database is an ephemeral SQLite file in /tmp, created and
filled with the recorded TF-A4 runs (traceforge.showcase_seed) on cold start. Writes return 403
(TRACEFORGE_SHOWCASE_MODE). The built UI is served by Vercel's CDN from frontend/dist.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
for k, v in {
    "TRACEFORGE_ENV": "prod",
    "TRACEFORGE_SHOWCASE_MODE": "true",
    "TRACEFORGE_DB_PASSWORD": "unused-sqlite",
    "TRACEFORGE_DATABASE_URL_OVERRIDE": "sqlite:////tmp/traceforge-showcase.db",
}.items():
    os.environ.setdefault(k, v)

from fastapi import FastAPI  # noqa: E402

from traceforge import database, showcase_seed  # noqa: E402
from traceforge.guidance import models as _g  # noqa: E402,F401
from traceforge.incidents import models as _i  # noqa: E402,F401
from traceforge.main import app as api  # noqa: E402
from traceforge.repair import models as _r  # noqa: E402,F401
from traceforge.reviews import models as _v  # noqa: E402,F401

database.Base.metadata.create_all(database.engine)
with database.SessionLocal() as db:
    showcase_seed.seed(db)
    db.commit()

app = FastAPI(title="TraceForge showcase", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
