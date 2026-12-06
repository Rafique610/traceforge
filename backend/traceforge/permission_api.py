# ruff: noqa: E501
"""Permission requests in the product: audit-trail storage, engineer decisions, and the broker the
background investigation waits on (agent/permissions.py explains when a request is raised).

Storage is the insert-only audit trail (no new table): a `permission_requested` event holds the
request (its payload_sha256 is the request hash), `permission_decided` the engineer's decision,
`permission_expired` a request nobody answered in time (treated as rejected). A decision must name
the request hash it saw: a request that changed, or was already decided, answers 409, so an
approval can never apply to anything but the exact request (file, key, content hashes) shown.

Routes:
  GET  /incidents/{id}/permissions                    every request with its status
  POST /incidents/{id}/permissions/{rid}/decision     {decision: approve|reject, request_sha256, reviewer, note}
  GET  /permissions/pending                           open requests across incidents (UI notification)
The public showcase is read-only (every non-GET answers 403 there).
"""

from __future__ import annotations

import hashlib
import json
import time
import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from traceforge.agent.permissions import Decision, PermissionRequest
from traceforge.database import get_db
from traceforge.incidents import repository
from traceforge.incidents.models import AuditEvent

REQUESTED, DECIDED, EXPIRED = "permission_requested", "permission_decided", "permission_expired"
router = APIRouter(tags=["permissions"])
Db = Annotated[Session, Depends(get_db)]


def _sha(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _event(incident_id: uuid.UUID, actor: str, kind: str, payload: dict) -> AuditEvent:
    return AuditEvent(incident_id=incident_id, actor=actor, event_type=kind, from_state=None,
                      to_state=None, payload=payload, payload_sha256=_sha(payload))  # fmt: skip


def requests_of(events: list[AuditEvent]) -> list[dict]:
    """Requests with status pending | approved | rejected | expired, oldest first."""
    out: dict[str, dict] = {}
    for e in events:
        p = e.payload or {}
        if e.event_type == REQUESTED:
            out[p["id"]] = {"request": p, "request_sha256": e.payload_sha256, "status": "pending",
                            "requested_at": e.created_at.isoformat(), "decision": None}  # fmt: skip
        elif e.event_type in (DECIDED, EXPIRED) and p.get("request_id") in out:
            r = out[p["request_id"]]
            r["status"] = (
                "expired"
                if e.event_type == EXPIRED
                else ("approved" if p["approved"] else "rejected")
            )
            r["decision"] = {
                "by": e.actor,
                "note": p.get("note", ""),
                "at": e.created_at.isoformat(),
            }
    return list(out.values())


class DbBroker:
    """Records the request, then waits (polling the audit trail) for the engineer's decision.
    Runs inside the investigation's background thread; the HTTP request that decides is separate."""

    def __init__(
        self, sf: sessionmaker, incident_id: uuid.UUID, timeout_s: float = 900, poll_s: float = 1.0
    ):
        self.sf, self.incident_id, self.timeout_s, self.poll_s = sf, incident_id, timeout_s, poll_s

    def decide(self, req: PermissionRequest) -> Decision:
        with self.sf() as db:
            repository.add_event(db, _event(self.incident_id, "agent", REQUESTED, req.payload()))
            db.commit()
        deadline = time.monotonic() + self.timeout_s
        while time.monotonic() < deadline:
            with self.sf() as db:
                for r in requests_of(repository.list_events(db, self.incident_id)):
                    if r["request"]["id"] == req.id and r["status"] != "pending":
                        return Decision(
                            r["status"] == "approved", r["decision"]["by"], r["decision"]["note"]
                        )
            time.sleep(self.poll_s)
        with self.sf() as db:
            repository.add_event(db, _event(self.incident_id, "system", EXPIRED,
                                            {"request_id": req.id, "approved": False}))  # fmt: skip
            db.commit()
        return Decision(False, "timeout", "no decision before the deadline")


class DecisionIn(BaseModel):
    decision: Literal["approve", "reject"]
    request_sha256: str = Field(min_length=64, max_length=64)
    reviewer: str = Field(min_length=1, max_length=80)
    note: str = Field(default="", max_length=500)


@router.get("/incidents/{incident_id}/permissions")
def list_permissions(incident_id: uuid.UUID, db: Db) -> list[dict]:
    if repository.get_incident(db, incident_id) is None:
        raise HTTPException(404, "incident not found")
    return requests_of(repository.list_events(db, incident_id))


@router.post("/incidents/{incident_id}/permissions/{request_id}/decision", status_code=201)
def decide(incident_id: uuid.UUID, request_id: str, body: DecisionIn, db: Db) -> dict:
    if repository.get_incident(db, incident_id) is None:
        raise HTTPException(404, "incident not found")
    match = [
        r
        for r in requests_of(repository.list_events(db, incident_id))
        if r["request"]["id"] == request_id
    ]
    if not match:
        raise HTTPException(404, "permission request not found")
    r = match[0]
    if r["status"] != "pending":
        raise HTTPException(409, f"request already {r['status']}")
    if body.request_sha256 != r["request_sha256"]:
        raise HTTPException(409, "the request changed since it was shown; reload and decide again")
    payload = {"request_id": request_id, "request_sha256": r["request_sha256"],
               "approved": body.decision == "approve", "note": body.note,
               "scope": {"files": r["request"]["files"], "config_key": r["request"]["config_key"],
                         "binding": r["request"]["binding"]}}  # fmt: skip
    repository.add_event(db, _event(incident_id, f"reviewer:{body.reviewer}", DECIDED, payload))
    db.commit()
    return {"request_id": request_id, "status": "approved" if payload["approved"] else "rejected"}


@router.get("/permissions/pending")
def pending(db: Db) -> list[dict]:
    rows = db.scalars(
        select(AuditEvent)
        .where(AuditEvent.event_type.in_((REQUESTED, DECIDED, EXPIRED)))
        .order_by(AuditEvent.id)
    )
    by_inc: dict[uuid.UUID, list[AuditEvent]] = {}
    for e in rows:
        by_inc.setdefault(e.incident_id, []).append(e)
    out = []
    for inc_id, evs in by_inc.items():
        for r in requests_of(evs):
            if r["status"] == "pending":
                out.append({"incident_id": str(inc_id), "request_id": r["request"]["id"], "kind": r["request"]["kind"],
                            "files": r["request"]["files"], "config_key": r["request"]["config_key"],
                            "requested_at": r["requested_at"]})  # fmt: skip
    return out
