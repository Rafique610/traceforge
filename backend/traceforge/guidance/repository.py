"""All DB access for engineer guidance."""

import uuid
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from traceforge.guidance.models import EngineerGuidance


def add_guidance(db: Session, row: EngineerGuidance) -> EngineerGuidance:
    db.add(row)
    db.flush()
    return row


def list_guidance(
    db: Session, incident_id: uuid.UUID, *, unconsumed: bool = False
) -> list[EngineerGuidance]:
    stmt = select(EngineerGuidance).where(EngineerGuidance.incident_id == incident_id)
    if unconsumed:
        stmt = stmt.where(EngineerGuidance.consumed.is_(False))
    return list(db.scalars(stmt.order_by(EngineerGuidance.id)))


def mark_consumed(db: Session, rows: list[EngineerGuidance]) -> None:
    now = datetime.now(UTC)
    for row in rows:
        row.consumed, row.consumed_at = True, now
    db.flush()
