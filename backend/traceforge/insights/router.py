"""Read-only insight endpoints for the UI: committed snapshots (built by
scripts/build_showcase_insights.py from result files and the real code graph) and live system facts.
No model calls; nothing here changes state."""

import json
from functools import cache
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from traceforge import __version__
from traceforge.config import Settings, get_settings
from traceforge.database import get_db
from traceforge.incidents.models import AuditEvent, Incident
from traceforge.reviews.models import Review

router = APIRouter(prefix="/insights", tags=["insights"])
DATA = Path(__file__).resolve().parents[1] / "showcase_data" / "insights"
NAMES = {"experiments", "repository", "demo-cases", "settings", "hierarchy", "results"}


@cache
def _load(name: str) -> Any:
    path = DATA / f"{name.replace('-', '_')}.json"
    if not path.exists():
        raise HTTPException(404, f"snapshot {name} not built")
    return json.loads(path.read_text("utf-8"))


@router.get("/system")
def system(
    db: Annotated[Session, Depends(get_db)], settings: Annotated[Settings, Depends(get_settings)]
) -> dict:
    """What this deployment actually is: mode, version and the incidents it holds."""
    states: dict[str, int] = {}
    reached: dict[str, int] = {}
    reviews: dict[str, int] = {}
    recent: list[dict] = []
    try:
        rows = db.execute(select(Incident.state, func.count()).group_by(Incident.state)).all()
        states = {str(getattr(s, "value", s)): n for s, n in rows}
        ever = select(AuditEvent.to_state, func.count(func.distinct(AuditEvent.incident_id)))
        for s, n in db.execute(ever.group_by(AuditEvent.to_state)).all():
            if s is not None:
                reached[str(getattr(s, "value", s))] = n
        by_dec = select(Review.decision, func.count()).group_by(Review.decision)
        for d, n in db.execute(by_dec).all():
            reviews[str(getattr(d, "value", d))] = n
        newest = (AuditEvent.created_at.desc(), AuditEvent.id.desc())
        last = select(AuditEvent).order_by(*newest).limit(8)
        recent = [
            {"incident_id": str(e.incident_id), "event_type": e.event_type, "actor": e.actor,
             "to_state": str(getattr(e.to_state, "value", e.to_state)) if e.to_state else None,
             "created_at": e.created_at.isoformat() if e.created_at else None}
            for e in db.scalars(last)
        ]  # fmt: skip
        db_ok = True
    except SQLAlchemyError:
        db_ok = False
    from traceforge.investigation import provider_ready

    return {
        "version": __version__,
        "env": settings.env,
        "showcase": bool(settings.showcase_mode),
        "db": "up" if db_ok else "down",
        "incidents_by_state": states,
        "incidents_total": sum(states.values()),
        "incidents_ever_reached": reached,
        "reviews_by_decision": reviews,
        "recent_events": recent,
        "model_calls_enabled": (not settings.showcase_mode) and provider_ready(settings),
        "llm_provider": settings.llm_provider,
        "retrieval": "hybrid (semantic anchors + graph + hierarchy + evidence ranking)",
    }


@router.get("/{name}")
def snapshot(name: str) -> Any:
    if name not in NAMES:
        raise HTTPException(404, "unknown snapshot")
    return _load(name)
