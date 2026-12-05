"""Review decision `changes_requested`: hash-bound like approve/reject, sends the incident back to
CREATED (re-investigation allowed); a later round reviews only the patch frozen in that round."""

import hashlib

from support import DIFF, SHA, runtime_incident, verified_incident

from traceforge.guidance import repository as guidance_repo
from traceforge.incidents import repository as incidents
from traceforge.incidents import service as lifecycle
from traceforge.incidents.states import State
from traceforge.repair import repository as repair_repo
from traceforge.repair.models import Patch
from traceforge.reviews import repository as review_repo

CR = {"decision": "changes_requested", "reviewer": "Ruhan", "patch_sha256": SHA,
      "comment": "the divisor must count units, not lines"}  # fmt: skip


def _post(client, inc, **over):
    return client.post(f"/incidents/{inc.id}/review", json={**CR, **over})


def _second_round(db, inc, patch_diff=None):
    """Walk the incident through a re-investigation (what the pipeline would write)."""
    db.expire_all()  # the review was written through the API session
    sha2 = hashlib.sha256(patch_diff.encode()).hexdigest() if patch_diff else None
    for to, payload in [
        (State.SNAPSHOT_LOCKED, {}), (State.EVIDENCE_COLLECTED, {}), (State.CONTEXT_RETRIEVED, {}),
        (State.DIAGNOSED, {"evidence_ids": ["EV-0001"], "target": "app.py::f"}),
    ]:  # fmt: skip
        lifecycle.transition(db, inc.id, to, "system", payload)
    if sha2:
        lifecycle.transition(db, inc.id, State.PATCH_PROPOSED, "agent", {"patch_sha256": sha2})
        lifecycle.transition(db, inc.id, State.VALIDATING, "system")
        lifecycle.transition(
            db,
            inc.id,
            State.VERIFIED,
            "system",
            {"repro_before": "failed", "repro_after": "passed"},
        )
        repair_repo.add_patch(
            db, Patch(incident_id=inc.id, diff=patch_diff, sha256=sha2, paths=["app.py"])
        )
        db.commit()
    lifecycle.transition(db, inc.id, State.REVIEW_PENDING, "agent", {})
    return sha2


def test_changes_requested_returns_to_created_and_keeps_comment_as_guidance(db, client):
    inc = verified_incident(db)
    res = _post(client, inc)
    assert res.status_code == 201 and res.json()["decision"] == "changes_requested"
    db.expire_all()
    assert incidents.get_incident(db, inc.id).state is State.CREATED
    ev = incidents.list_events(db, inc.id)
    back = [e for e in ev if e.from_state is State.REVIEW_PENDING and e.to_state is State.CREATED]
    assert back and back[0].actor == "reviewer:Ruhan"
    assert back[0].payload["decision"] == "changes_requested"
    assert any(e.event_type == "engineer_guidance" for e in ev)
    notes = guidance_repo.list_guidance(db, inc.id, unconsumed=True)
    assert [(n.kind, n.text) for n in notes] == [("change_request", CR["comment"])]
    assert review_repo.get_review(db, inc.id).decision == "changes_requested"


def test_changes_requested_is_hash_bound(db, client):
    inc = verified_incident(db)
    assert _post(client, inc, patch_sha256=None).status_code == 422
    bad = ("0" if SHA[0] != "0" else "1") + SHA[1:]
    assert _post(client, inc, patch_sha256=bad).status_code == 409
    db.expire_all()
    assert incidents.get_incident(db, inc.id).state is State.REVIEW_PENDING
    assert review_repo.get_review(db, inc.id) is None


def test_changes_requested_without_patch_and_illegal_states(db, client):
    inc = runtime_incident(db)
    assert _post(client, inc, patch_sha256=None).status_code == 201
    # now CREATED: any review is an illegal transition until it is investigated again
    assert _post(client, inc, patch_sha256=None).status_code == 409
    assert _post(client, inc, decision="approve", patch_sha256=None).status_code == 409


def test_second_round_reviews_only_the_new_patch(db, client):
    inc = verified_incident(db)
    assert _post(client, inc).status_code == 201
    new_diff = DIFF.replace("+x = 2", "+x = 3")
    sha2 = _second_round(db, inc, new_diff)
    approve = {"decision": "approve", "reviewer": "Ruhan"}
    assert _post(client, inc, **approve, patch_sha256=SHA).status_code == 409  # old patch
    assert _post(client, inc, **approve, patch_sha256=sha2).status_code == 201
    db.expire_all()
    assert incidents.get_incident(db, inc.id).state is State.CLOSED
    assert review_repo.get_review(db, inc.id).decision == "approve"
    assert repair_repo.get_patch(db, inc.id).sha256 == sha2


def test_second_round_without_patch_cannot_approve_the_stale_one(db, client):
    inc = verified_incident(db)
    assert _post(client, inc).status_code == 201
    _second_round(db, inc)  # re-investigation ended without a patch (runtime dependency)
    approve = {"decision": "approve", "reviewer": "Ruhan"}
    assert _post(client, inc, **approve, patch_sha256=SHA).status_code == 422
