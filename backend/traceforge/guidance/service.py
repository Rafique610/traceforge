"""Engineer guidance: stored per incident, written to the audit trail, and turned into clearly
labelled `engineer_note` evidence items when the incident is (re)investigated."""

import hashlib
import json
import re
import uuid
from typing import Any

from sqlalchemy.orm import Session

from traceforge.contracts.evidence import EvidenceItem
from traceforge.evidence.redaction import redact_text
from traceforge.guidance import repository
from traceforge.guidance.models import EngineerGuidance
from traceforge.incidents import repository as incidents
from traceforge.incidents.models import AuditEvent, EvidenceItemRow, Incident

ACTOR = "reviewer:engineer"  # within the documented actor set (system / agent / reviewer:<name>)
NOTE_PREFIX = "ENGINEER-SUPPLIED NOTE"


def _sha(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()


def add_guidance(
    db: Session, incident: Incident, kind: str, text: str, actor: str = ACTOR, commit: bool = True
) -> EngineerGuidance:
    """Store the note and its `engineer_guidance` audit event in one transaction."""
    row = repository.add_guidance(
        db, EngineerGuidance(incident_id=incident.id, kind=kind, text=redact_text(text))
    )
    payload = {"guidance_id": row.id, "kind": kind, "text": row.text}
    incidents.add_event(
        db,
        AuditEvent(
            incident_id=incident.id, actor=actor, event_type="engineer_guidance",
            from_state=incident.state, to_state=None, payload=payload,
            payload_sha256=_sha(payload),
        ),
    )  # fmt: skip
    if commit:
        db.commit()
    return row


def note_content(row: EngineerGuidance) -> str:
    return f"{NOTE_PREFIX} ({row.kind}; typed by an engineer, not observed at runtime): {row.text}"


def as_evidence(row: EngineerGuidance, ev_id: str, service: str) -> EvidenceItem:
    content = note_content(row)
    return EvidenceItem(
        id=ev_id,
        kind="engineer_note",
        service=service,
        content=content,
        sha256=hashlib.sha256(content.encode()).hexdigest(),
        scope="static",
        basis="declared",
        origin=f"engineer:{row.kind}",
    )


def note_label(content: str) -> tuple[str, str, str]:
    """(scope, basis, origin) of a stored engineer note: the rows do not store provenance, and the
    generic derivation would call a note "runtime/observed"."""
    m = re.match(rf"{NOTE_PREFIX} \((\w+);", content)
    return "static", "declared", f"engineer:{m.group(1) if m else 'note'}"


def _num(ev_id: str) -> int:
    return int(ev_id.removeprefix("EV-"))


def attach_guidance(db: Session, incident_id: uuid.UUID, evidence: Any) -> list[EvidenceItem]:
    """Append this incident's engineer notes to `evidence.items` (in place) and store the new ones
    as evidence rows, so a diagnosis may cite them (DIAGNOSED guard). Notes stored by an earlier
    investigation keep their ids; unconsumed notes get ids after every id already in use and are
    then marked consumed. Commits. Returns the newly added items."""
    items = getattr(evidence, "items", None)
    if items is None:
        return []
    service = items[0].service if items else ""
    stored = incidents.list_evidence(db, incident_id)
    present = {i.id for i in items}
    for row in stored:  # notes from an earlier round: same id, same content as stored
        if row.kind == "engineer_note" and row.id not in present:
            items.append(
                EvidenceItem(
                    id=row.id, kind="engineer_note", service=row.service, content=row.content,
                    sha256=row.sha256, scope="static", basis="declared",
                    origin=note_label(row.content)[2],
                )
            )  # fmt: skip
            present.add(row.id)
    pending = repository.list_guidance(db, incident_id, unconsumed=True)
    if not pending:
        return []
    n = max([_num(i) for i in present] + [_num(r.id) for r in stored] + [0])
    new = []
    for row in pending:
        n += 1
        item = as_evidence(row, f"EV-{n:04d}", service)
        items.append(item)
        new.append(item)
    db.add_all(
        EvidenceItemRow(
            incident_id=incident_id, **i.model_dump(exclude={"scope", "basis", "origin"})
        )
        for i in new
    )
    repository.mark_consumed(db, pending)
    db.commit()
    return new
