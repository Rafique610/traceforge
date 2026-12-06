"""`python -m traceforge.showcase_seed`: fill an EMPTY database with recorded TF-A4 investigations.

The public showcase cannot run the Docker sandbox or call a model, so it shows real runs that were
recorded earlier (fixtures in traceforge/showcase_data/, built by scripts/build_showcase_fixture.py
from results/final/tfa4/...). Each run is replayed through the normal lifecycle: the same
`transition` guards (DIAGNOSED needs stored evidence ids, VERIFIED needs failed->passed), the same
evidence, patch and validation-run tables, so the UI shows it like any investigation. Nothing is
invented: payloads come from the saved artifacts; the first audit event (`recorded_run`) names the
source run, and the incident timestamps are the seed time, not the recording time.
Does nothing when the incidents table already has rows. The API container runs it after
`alembic upgrade head` only when TRACEFORGE_SHOWCASE_SEED=true.
"""

from __future__ import annotations

import hashlib
import json
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from traceforge.agent.persist import diagnosed_payload, record_missing_evidence, save_outcome
from traceforge.contracts.case_manifest import REPAIRABLE
from traceforge.contracts.evidence import EvidenceBundle
from traceforge.incidents import repository, service
from traceforge.incidents.models import AuditEvent, Incident
from traceforge.incidents.schemas import IncidentCreate
from traceforge.incidents.states import State
from traceforge.repair.models import ValidationRun
from traceforge.repair.repository import add_validation_run

DATA = Path(__file__).parent / "showcase_data"


def _event(inc: Incident, kind: str, payload: dict) -> AuditEvent:
    return AuditEvent(
        incident_id=inc.id, actor="system", event_type=kind, from_state=inc.state, to_state=None,
        payload=payload,
        payload_sha256=hashlib.sha256(
            json.dumps(payload, sort_keys=True, default=str).encode()
        ).hexdigest(),
    )  # fmt: skip


def _target(d: dict, service_name: str) -> str | None:
    if d.get("config_key"):
        svc, dot, key = d["config_key"].rpartition(".")
        return f"{svc if dot else service_name}.{key.upper()}"
    return f"{d['path']}::{d['qualname']}" if d.get("path") else None


def _runs(inc: Incident, fx: dict) -> list[ValidationRun]:
    """Validation rows from recorded counts only (no test names): baseline + each attempt."""
    rows = []

    def add(attempt: int, suite: str, passed: int, failed: int) -> None:
        outcome = "passed" if failed == 0 and passed > 0 else "failed"
        rows.append(ValidationRun(incident_id=inc.id, attempt=attempt, suite=suite,
                                  passed=passed, failed=failed, outcome=outcome, tests=[]))  # fmt: skip  # noqa: E501

    for suite, c in ((fx["symptom"] or {}).get("counts") or {}).items():
        add(0, suite, c.get("passed", 0), c.get("failed", 0))
    for a in fx["repair"]["attempts"]:
        c = a.get("counts") or {}
        if "repro_passed" in c:
            add(a["n"], "reproducer", c["repro_passed"], c["repro_failed"])
        if "visible_passed" in c:
            add(a["n"], "visible", c["visible_passed"], c["visible_failed"])
    return rows


def _permissions(db: Session, inc: Incident, fx: dict, kind: str) -> None:
    """Recorded permission requests of an evaluation run, replayed as audit events. The decision
    is the run's declared policy (no engineer took part); the actor says so."""
    from traceforge.permission_api import DECIDED, REQUESTED
    from traceforge.permission_api import _event as perm_event

    perm = fx.get("permissions") or {}
    for row in perm.get("log") or []:
        req = row.get("request")
        if not req or req.get("kind") != kind or not row.get("decision"):
            continue
        repository.add_event(db, perm_event(inc.id, "agent", REQUESTED, req))
        dec = row["decision"]
        actor = f"{dec['by']} (evaluation run, no human)"
        repository.add_event(db, perm_event(inc.id, actor, DECIDED, {
            "request_id": req["id"], "request_sha256": row.get("request_sha256"),
            "approved": dec["approved"], "note": "recorded evaluation policy decision",
            "scope": {"files": req["files"], "config_key": req["config_key"],
                      "binding": req["binding"]}}))  # fmt: skip
    db.commit()


def replay(db: Session, fx: dict) -> Incident:
    """Insert one recorded investigation through the normal lifecycle (commits)."""
    ev = fx["evidence"]
    svc = ev["items"][0]["service"]
    # Stable id per recorded run, so links work across instances that each seed their own database.
    key = f"traceforge-showcase/{fx['case_id']}/{fx['source_tag']}"
    issue = next((i["content"] for i in ev["items"] if i.get("kind") == "issue"), None)
    data = IncidentCreate(case_id=fx["case_id"], service=svc, symptom=issue, source="lab_case")
    inc = service.create_incident(db, data, incident_id=uuid.uuid5(uuid.NAMESPACE_URL, key))
    run = fx["run"]
    repository.add_event(db, _event(inc, "recorded_run", {"source_tag": fx["source_tag"],
                                                          "why": fx["why"], **run}))  # fmt: skip
    db.commit()
    go = lambda to, actor="system", payload=None: service.transition(db, inc.id, to, actor, payload)  # noqa: E731,E501
    go(State.SNAPSHOT_LOCKED, payload={"base_sha": ev["base_sha"]})
    bundle = EvidenceBundle.model_validate({**ev, "incident_id": str(inc.id)})
    repository.save_evidence_bundle(db, bundle)
    db.commit()
    go(State.EVIDENCE_COLLECTED, payload={"items": len(bundle.items)})
    ranked = [
        {"id": h.get("id"), "path": h.get("path"), "start_line": (h.get("lines") or [None])[0],
         "end_line": (h.get("lines") or [None, None])[-1], "score": h.get("score"),
         "reasons": h.get("reasons", [])}
        for h in fx["context"]["hits"]
    ]  # fmt: skip
    go(State.CONTEXT_RETRIEVED, payload={"hits": fx["context"]["n_retrieved"], "ranked": ranked})
    _permissions(db, inc, fx, "config_key")

    d = fx["diagnosis"] or {}
    cause = d.get("cause_class") or "insufficient_evidence"
    rr = None
    if cause == "insufficient_evidence":
        reason = run.get("failure_category") or "insufficient_evidence"
        go(State.INCONCLUSIVE, "agent", {"reason": reason})
        go(State.REVIEW_PENDING, "agent", {"reason": reason})
    else:
        diag = SimpleNamespace(
            evidence_ids=d["supporting_evidence_ids"], target=_target(d, svc), cause_class=cause,
            contradicting_ids=d.get("contradicting_evidence_ids", []),
        )  # fmt: skip
        usage = SimpleNamespace(
            provider=run.get("provider"), model=run.get("model"), tokens_in=run.get("tokens_in"),
            tokens_out=run.get("tokens_out"), latency_ms=run.get("latency_ms") or 0,
            cache_hits=0, list_price_usd=None,
        )  # fmt: skip
        go(State.DIAGNOSED, "agent", diagnosed_payload(diag, SimpleNamespace(**d), usage))
        rep = fx["repair"]
        if cause in REPAIRABLE and fx.get("patch_diff"):
            diff = fx["patch_diff"]
            sha = hashlib.sha256(diff.encode()).hexdigest()
            rr = SimpleNamespace(diff=diff, patch_sha256=sha,
                                 signature_changed=rep["signature_changed"])  # fmt: skip
            go(State.PATCH_PROPOSED, "agent", {"patch_sha256": sha})
            _permissions(db, inc, fx, "file_write")
            go(State.VALIDATING)
            verified = rep["outcome"] == "TEST_VERIFIED_IN_LAB"
            last = (rep["attempts"] or [{}])[-1].get("counts") or {}
            after = (
                "passed" if last.get("repro_passed") and not last.get("repro_failed") else "failed"
            )  # noqa: E501
            go(State.VERIFIED if verified else State.UNVERIFIED, payload={
                "repro_before": "failed", "repro_after": after, "patch_sha256": sha,
                "outcome": rep["outcome"], "reason": rep["reason"]})  # fmt: skip
            go(State.REVIEW_PENDING, "agent", {"reason": rep["reason"], "outcome": rep["outcome"]})
        else:
            go(State.REVIEW_PENDING, "agent", {"cause_class": cause})
    db.refresh(inc)
    save_outcome(db, inc, cause_class=cause, base_sha=ev["base_sha"], rr=rr, runlog=None)
    for row in _runs(inc, fx) if rr is not None else []:
        add_validation_run(db, row)
    db.commit()
    if cause == "insufficient_evidence":
        record_missing_evidence(db, inc, bundle, run.get("failure_category"))
    return inc


def load_fixtures(data: Path = DATA) -> list[dict[str, Any]]:
    return [json.loads(p.read_text("utf-8")) for p in sorted(data.glob("*.json"))]


def seed(db: Session, data: Path = DATA) -> int:
    """Replay every fixture when no incident exists yet; returns how many were inserted."""
    if db.scalar(select(func.count()).select_from(Incident)):
        return 0
    fixtures = load_fixtures(data)
    for fx in fixtures:
        replay(db, fx)
    return len(fixtures)


def main() -> int:
    from traceforge import database

    with database.SessionLocal() as db:
        n = seed(db)
    print(f"showcase seed: inserted {n} recorded investigations" if n else
          "showcase seed: incidents table not empty, nothing inserted")  # fmt: skip
    return 0


if __name__ == "__main__":
    sys.exit(main())
