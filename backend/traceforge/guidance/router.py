import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from traceforge.database import get_db
from traceforge.guidance import repository, service
from traceforge.guidance.schemas import GuidanceCreate, GuidanceOut
from traceforge.incidents import repository as incidents

router = APIRouter(prefix="/incidents", tags=["guidance"])
Db = Annotated[Session, Depends(get_db)]


def _incident_or_404(db: Session, incident_id: uuid.UUID):
    inc = incidents.get_incident(db, incident_id)
    if inc is None:
        raise HTTPException(404, "incident not found")
    return inc


@router.post("/{incident_id}/guidance", status_code=201, response_model=GuidanceOut)
def add_guidance(incident_id: uuid.UUID, body: GuidanceCreate, db: Db):
    return service.add_guidance(db, _incident_or_404(db, incident_id), body.kind, body.text)


@router.get("/{incident_id}/guidance", response_model=list[GuidanceOut])
def list_guidance(incident_id: uuid.UUID, db: Db):
    _incident_or_404(db, incident_id)
    return repository.list_guidance(db, incident_id)
