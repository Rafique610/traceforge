# ruff: noqa: E501
"""Reinvestigation: every re-run is a NEW incident (an execution) on a fresh, disposable copy.

Why a new incident: the state machine only starts from CREATED and its audit trail is insert-only,
so an old investigation is never rewritten. The new incident carries a `reinvestigation_of` event
that names the origin; saved runs and new executions are told apart from their events.

The disposable copy is the one `InvestigationFactory.build` already creates per incident
(`<scratch>/repos/inv-<incident id>`, rebuilt from the dataset case by `build_repo`, so the dataset,
the lab sources, the hidden tests and every gold file are only ever READ). For executions it is
kept after the run, so it can be inspected, and removed on request. Nothing here calls the model:
only POST /reinvestigate starts a run, and it needs the same configuration as /investigate.

Safety: every path under a workspace goes through `safe_join` (no absolute paths, no `..`, no
symlink or junction on the way, resolved path inside the workspace); deletion accepts only the
workspace directory of a reinvestigation incident that is not running.
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.orm import Session, sessionmaker

from traceforge.config import Settings, get_settings
from traceforge.database import get_db
from traceforge.incidents import repository, service
from traceforge.incidents.models import AuditEvent
from traceforge.incidents.schemas import IncidentCreate
from traceforge.investigation import (
    InvestigationFactory,
    _lock,
    _progress,
    _running,
    get_factory,
    get_session_factory,
    investigate,
)

router = APIRouter(prefix="/incidents", tags=["executions"])

ORIGIN_EVENT, WORKSPACE_EVENT, CLEANED_EVENT = (
    "reinvestigation_of",
    "execution_workspace",
    "execution_cleaned",
)
MAX_FILE_BYTES = 200_000
MAX_LISTING = 500
HIDDEN_NAMES = {".git"}
PROTECTED = [
    "datasets/ (cases, gold labels, expected patches, hidden tests, reproducers)",
    "lab/ (the source repositories the copy is built from)",
    "results/ (frozen evaluation results)",
    "earlier incidents and their audit trails",
]


def exec_root() -> Path:
    from traceforge.agent.lab_collect import SCRATCH

    return Path(SCRATCH) / "repos"


def workspace_path(incident_id: uuid.UUID) -> Path:
    return exec_root() / f"inv-{incident_id}"


def safe_join(root: Path, rel: str) -> Path:
    """`rel` inside `root`, or ValueError. No absolute path, no `..`, no symlink or junction on
    the way, and the resolved path must stay under the resolved root."""
    if not rel:
        return root
    if "\x00" in rel or rel.startswith(("/", "\\")) or Path(rel).is_absolute() or ":" in rel:
        raise ValueError("path must be relative to the workspace")
    parts = Path(rel.replace("\\", "/")).parts
    if any(p in ("..", "") for p in parts):
        raise ValueError("path must not contain '..'")
    cur = root
    for p in parts:
        cur = cur / p
        if cur.is_symlink() or os.path.isjunction(cur):
            raise ValueError("symbolic links are not followed")
    if not cur.resolve().is_relative_to(root.resolve()):
        raise ValueError("path escapes the workspace")
    return cur


def _events(db: Session, incident_id: uuid.UUID) -> list[AuditEvent]:
    return repository.list_events(db, incident_id)


def origin_of(db: Session, incident_id: uuid.UUID) -> str | None:
    for e in _events(db, incident_id):
        if e.event_type == ORIGIN_EVENT:
            return e.payload.get("origin_incident_id")
    return None


def is_execution(db: Session, incident_id: uuid.UUID) -> bool:
    return origin_of(db, incident_id) is not None


def keep_workspace(sf: sessionmaker, incident_id: uuid.UUID) -> bool:
    with sf() as db:
        return is_execution(db, incident_id)


def children_of(db: Session, origin_id: uuid.UUID) -> list[dict]:
    """Executions started from `origin_id`, newest first."""
    out = []
    for inc in repository.list_incidents(db, None, 500, 0)[0]:
        if str(inc.id) != str(origin_id) and origin_of(db, inc.id) == str(origin_id):
            out.append(
                {
                    "incident_id": str(inc.id),
                    "state": str(inc.state),
                    "created_at": inc.created_at.isoformat(),
                }
            )
    return out


def _tree_count(root: Path) -> int:
    n = 0
    for _dir, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in HIDDEN_NAMES]
        n += len(files)
    return n


@router.get("/{incident_id}/execution")
def execution_info(incident_id: uuid.UUID, db: Annotated[Session, Depends(get_db)]) -> dict:
    inc = repository.get_incident(db, incident_id)
    if inc is None:
        raise HTTPException(404, "incident not found")
    evs = _events(db, incident_id)
    origin = origin_of(db, incident_id)
    kind = (
        "reinvestigation"
        if origin
        else "saved_run"
        if any(e.event_type == "recorded_run" for e in evs)
        else "investigation"
    )
    ws = workspace_path(incident_id)
    cleaned = any(e.event_type == CLEANED_EVENT for e in evs)
    with _lock:
        running = incident_id in _running
    return {
        "incident_id": str(incident_id),
        "kind": kind,
        "origin_incident_id": origin,
        "reinvestigations": children_of(db, incident_id) if inc.case_id else [],
        "running": running,
        "workspace": {
            "exists": ws.is_dir(),
            "label": ws.name,
            "cleaned": cleaned,
            "files": _tree_count(ws) if ws.is_dir() else 0,
            "note": "A disposable copy built from the dataset case for this execution only."
            if kind == "reinvestigation"
            else "Only reinvestigations keep their working copy.",
        },
        "protected": PROTECTED,
        "can_reinvestigate": bool(inc.case_id),
    }


@router.get("/{incident_id}/execution/files")
def execution_files(
    incident_id: uuid.UUID, db: Annotated[Session, Depends(get_db)], path: str = ""
) -> dict:
    inc = repository.get_incident(db, incident_id)
    if inc is None:
        raise HTTPException(404, "incident not found")
    if not is_execution(db, incident_id):
        raise HTTPException(404, "only a reinvestigation keeps a working copy")
    root = workspace_path(incident_id)
    if not root.is_dir():
        raise HTTPException(404, "the working copy no longer exists")
    try:
        target = safe_join(root, path)
    except ValueError as e:
        raise HTTPException(400, str(e)) from None
    if target.is_dir():
        items = []
        for p in sorted(target.iterdir(), key=lambda q: (not q.is_dir(), q.name.lower())):
            if p.name in HIDDEN_NAMES or p.is_symlink():
                continue
            items.append(
                {
                    "name": p.name,
                    "type": "dir" if p.is_dir() else "file",
                    "size": p.stat().st_size if p.is_file() else None,
                }
            )
            if len(items) >= MAX_LISTING:
                break
        return {"path": path, "type": "dir", "items": items}
    if not target.is_file():
        raise HTTPException(404, "not found")
    if target.stat().st_size > MAX_FILE_BYTES:
        raise HTTPException(413, f"file is larger than {MAX_FILE_BYTES} bytes")
    try:
        text = target.read_text("utf-8")
    except UnicodeDecodeError:
        raise HTTPException(415, "binary file") from None
    return {"path": path, "type": "file", "content": text}


@router.delete("/{incident_id}/execution")
def delete_execution(
    incident_id: uuid.UUID,
    db: Annotated[Session, Depends(get_db)],
    sf: Annotated[sessionmaker, Depends(get_session_factory)],
) -> dict:
    """Remove this execution's disposable copy. The incident and its audit trail stay."""
    if repository.get_incident(db, incident_id) is None:
        raise HTTPException(404, "incident not found")
    if not is_execution(db, incident_id):
        raise HTTPException(409, "only a reinvestigation's working copy can be deleted")
    with _lock:
        if incident_id in _running:
            raise HTTPException(409, "the execution is still running")
    ws = workspace_path(incident_id)
    removed = False
    if ws.exists() or ws.is_symlink():
        if (
            ws.is_symlink()
            or ws.parent.resolve() != exec_root().resolve()
            or not ws.name.startswith("inv-")
        ):
            raise HTTPException(409, "refusing to delete: unexpected workspace location")
        from traceforge.agent.e2e import rm_tree

        rm_tree(ws)
        removed = True
    db.rollback()
    _progress(sf, incident_id, CLEANED_EVENT, {"removed": removed, "label": ws.name})
    return {"removed": removed, "label": ws.name}


@router.post("/{incident_id}/reinvestigate", status_code=202)
def reinvestigate(
    incident_id: uuid.UUID,
    background: BackgroundTasks,
    db: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    factory: Annotated[InvestigationFactory, Depends(get_factory)],
    sf: Annotated[sessionmaker, Depends(get_session_factory)],
) -> dict:
    """Start a NEW investigation of the same lab case in a fresh disposable copy. This is the
    only operation here that calls the model."""
    origin = repository.get_incident(db, incident_id)
    if origin is None:
        raise HTTPException(404, "incident not found")
    if not origin.case_id:
        raise HTTPException(
            422, "only lab bugs can be re-investigated: the sandbox needs the bug's code and tests"
        )
    factory.check(settings, origin)  # 503 / 422 before anything is created
    new = service.create_incident(
        db, IncidentCreate(case_id=origin.case_id, service=origin.service, source="lab_case")
    )
    repository.add_event(
        db,
        AuditEvent(
            incident_id=new.id, actor="system", event_type=ORIGIN_EVENT, from_state=new.state,
            to_state=None, payload={"origin_incident_id": str(origin.id), "case_id": origin.case_id},
            payload_sha256=__import__("hashlib").sha256(str(origin.id).encode()).hexdigest(),
        ),
    )  # fmt: skip
    db.commit()
    new_id = new.id
    db.rollback()
    with _lock:
        _running.add(new_id)
    background.add_task(investigate, sf, factory, settings, new_id)
    return {"status": "started", "incident_id": str(new_id), "origin_incident_id": str(origin.id)}
