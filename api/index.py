"""Vercel serverless entrypoint for the public read-only showcase (free Hobby plan, no card).

Same app as deploy/hf/serve.py, but the database is an ephemeral SQLite file in /tmp, created and
filled with the recorded TF-A4 runs (traceforge.showcase_seed) on cold start. Writes return 403
(TRACEFORGE_SHOWCASE_MODE). The built UI is served by Vercel's CDN from frontend/dist.
"""

import os
import sys
from datetime import UTC
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
for k, v in {
    "TRACEFORGE_ENV": "prod",
    "TRACEFORGE_SHOWCASE_MODE": "true",
    "TRACEFORGE_DB_PASSWORD": "unused-sqlite",
    "TRACEFORGE_DATABASE_URL_OVERRIDE": "sqlite:////tmp/traceforge-showcase.db",
}.items():
    os.environ.setdefault(k, v)

from fastapi import FastAPI
from sqlalchemy.dialects.sqlite import base as sqlite_base
from traceforge import database, showcase_seed
from traceforge.guidance import models as _g  # noqa: F401
from traceforge.incidents import models as _i  # noqa: F401
from traceforge.main import app as api
from traceforge.repair import models as _r  # noqa: F401
from traceforge.reviews import models as _v  # noqa: F401

database.Base.metadata.create_all(database.engine)
with database.SessionLocal() as db:
    showcase_seed.seed(db)
    db.commit()

# SQLite stores datetimes without a zone; the app writes UTC, so mark reads as UTC (after seeding,
# so the seed itself runs unchanged). Otherwise browsers treat the times as local time.
_dt_processor = sqlite_base.DATETIME.result_processor


def _utc_result_processor(self, dialect, coltype):
    parse = _dt_processor(self, dialect, coltype)

    def process(value):
        d = parse(value) if parse else value
        return d.replace(tzinfo=UTC) if d is not None and d.tzinfo is None else d

    return process


sqlite_base.DATETIME.result_processor = _utc_result_processor
database.engine.dialect._type_memos.clear()  # drop processors cached while seeding

app = FastAPI(title="TraceForge showcase", docs_url=None, redoc_url=None, openapi_url=None)
app.mount("/api", api)
