"""Engineer guidance API and the investigation wrapper that hands it to the model as evidence."""

import uuid

from traceforge import investigation
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem
from traceforge.guidance import repository as guidance_repo
from traceforge.guidance import service as guidance
from traceforge.incidents import repository, service
from traceforge.incidents.schemas import IncidentCreate

Z = "0" * 64


def _incident(client) -> str:
    return client.post("/incidents", json={"symptom": "boom", "service": "shop_api"}).json()["id"]


def test_post_and_list_guidance_oldest_first_with_audit_event(client):
    iid = _incident(client)
    r1 = client.post(f"/incidents/{iid}/guidance", json={"kind": "hint", "text": "check units"})
    r2 = client.post(f"/incidents/{iid}/guidance", json={"kind": "question", "text": "why 503?"})
    assert r1.status_code == r2.status_code == 201
    body = r1.json()
    assert set(body) == {"id", "incident_id", "kind", "text", "created_at", "consumed"}
    assert (body["incident_id"], body["kind"], body["consumed"]) == (iid, "hint", False)
    got = client.get(f"/incidents/{iid}/guidance").json()
    assert [g["id"] for g in got] == [r1.json()["id"], r2.json()["id"]]
    events = [e for e in client.get(f"/incidents/{iid}/events").json()
              if e["event_type"] == "engineer_guidance"]  # fmt: skip
    assert [e["payload"]["kind"] for e in events] == ["hint", "question"]


def test_guidance_errors(client):
    iid = _incident(client)
    missing = uuid.uuid4()
    assert (
        client.post(
            f"/incidents/{missing}/guidance", json={"kind": "hint", "text": "x"}
        ).status_code
        == 404
    )  # noqa: E501
    assert client.get(f"/incidents/{missing}/guidance").status_code == 404
    for bad in ({"kind": "order", "text": "x"}, {"kind": "hint", "text": ""},
                {"kind": "hint", "text": "x" * 2001}, {"kind": "hint"}):  # fmt: skip
        assert client.post(f"/incidents/{iid}/guidance", json=bad).status_code == 422


def _item(n: int, kind: str = "issue") -> EvidenceItem:
    return EvidenceItem(id=f"EV-{n:04d}", kind=kind, service="shop_api", content=f"c{n}", sha256=Z)


class _Ctx:
    def __init__(self):
        self.seen, self.graph = None, "g"

    def retrieve(self, evidence, *a, **k):
        self.seen = [i.id for i in evidence.items]
        return "ctx"


def test_wrapper_adds_labelled_notes_stores_them_and_marks_consumed(db):
    inc = service.create_incident(db, IncidentCreate(symptom="boom", service="shop_api"))
    stored = EvidenceBundle(incident_id=str(inc.id), base_sha="b", compose_sha256=Z,
                            items=[_item(1), _item(2)])  # fmt: skip
    repository.save_evidence_bundle(db, stored)
    db.commit()
    guidance.add_guidance(db, inc, "hint", "look at orders.unit_count")
    guidance.add_guidance(db, inc, "constraint", "do not touch the API schema")

    # in memory the v5 pipeline already appended a symptom item (EV-0003, stored as well)
    bundle = stored.model_copy(update={"items": [*stored.items, _item(3)]})
    inner = _Ctx()
    wrapped = investigation._EngineerGuidanceContext(inner, db, inc.id)
    assert wrapped.retrieve(bundle, None, "G", 100) == "ctx" and wrapped.graph == "g"
    notes = [i for i in bundle.items if i.kind == "engineer_note"]
    assert [n.id for n in notes] == ["EV-0004", "EV-0005"]
    assert inner.seen == ["EV-0001", "EV-0002", "EV-0003"]  # retrieval ran on collected evidence
    assert [n.origin for n in notes] == ["engineer:hint", "engineer:constraint"]
    assert all(n.content.startswith("ENGINEER-SUPPLIED NOTE") for n in notes)
    assert "not observed at runtime" in notes[0].content
    assert {"EV-0004", "EV-0005"} <= {e.id for e in repository.list_evidence(db, inc.id)}
    assert all(g.consumed for g in guidance_repo.list_guidance(db, inc.id))

    # re-investigation: earlier notes keep their ids, a new note comes after every stored id
    guidance.add_guidance(db, inc, "evidence", "the worker log shows qty=3")
    again = stored.model_copy(update={"items": [*stored.items, _item(3)]})
    wrapped.retrieve(again, None, "G", 100)
    ids = [(i.id, i.origin) for i in again.items if i.kind == "engineer_note"]
    assert ids == [("EV-0004", "engineer:hint"), ("EV-0005", "engineer:constraint"),
                   ("EV-0006", "engineer:evidence")]  # fmt: skip
    assert guidance_repo.list_guidance(db, inc.id, unconsumed=True) == []


def test_wrapper_without_guidance_changes_nothing(db):
    inc = service.create_incident(db, IncidentCreate(symptom="boom", service="shop_api"))
    bundle = EvidenceBundle(incident_id=str(inc.id), base_sha="b", compose_sha256=Z,
                            items=[_item(1)])  # fmt: skip
    investigation._EngineerGuidanceContext(_Ctx(), db, inc.id).retrieve(bundle, None, "G", 1)
    assert [i.id for i in bundle.items] == ["EV-0001"]
    assert repository.list_evidence(db, inc.id) == []
