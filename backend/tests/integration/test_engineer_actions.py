"""Engineer actions end to end with the fake gateway: investigate -> request changes (comment
becomes guidance) -> re-investigate (guidance reaches the model as labelled evidence) -> approve
the new patch. Also checks the live progress events the UI polls."""

import json
import uuid

from test_sync1 import (  # its module puts tests/agent and the git helpers on sys.path
    FILES,
    FIX,
    SUBMIT_CODE,
    FakeChat,
    FakeFactory,
    make_client,
    make_repo,
    new_incident,
    resp,
    session_factory,  # noqa: F401  (fixture)
)

from traceforge.contracts.test_run import TestOutcome, TestRunResult
from traceforge.guidance.router import router as guidance_router


def _canned_runner():
    """Sandbox stand-in (no subprocess): the first reproducer run of an investigation fails (the
    bug), every later run passes (the patch fixed it)."""
    seen: list[str] = []

    def run(req):
        ok = not (req.suite == "reproducer" and "reproducer" not in seen)
        seen.append(req.suite)
        outcome = "passed" if ok else "failed"
        return TestRunResult(passed=int(ok), failed=int(not ok), stdout_tail="", duration_ms=1,
                             timed_out=False, tests=[TestOutcome(id=req.suite, outcome=outcome)])  # fmt: skip  # noqa: E501

    return run


class CannedFactory(FakeFactory):
    def build(self, settings, incident):
        plan = super().build(settings, incident)
        plan.run_tests = _canned_runner()  # fresh per investigation
        return plan


def test_request_changes_then_reinvestigate_with_guidance(session_factory, tmp_path):  # noqa: F811
    repo = make_repo(tmp_path / "r", FILES)
    chat = FakeChat(resp(SUBMIT_CODE), resp(content=FIX), resp(SUBMIT_CODE), resp(content=FIX))
    client = make_client(session_factory, CannedFactory(chat, repo))
    client.app.include_router(guidance_router)
    iid = new_incident(session_factory)

    assert client.post(f"/incidents/{iid}/investigate").status_code == 202
    events = client.get(f"/incidents/{iid}/events").json()
    kinds = [e["event_type"] for e in events]
    assert kinds[1] == "investigation_started" and "sandbox_run" in kinds
    assert [e["id"] for e in events] == sorted(e["id"] for e in events)
    sha = client.get(f"/incidents/{iid}/report").json()["patch"]["sha256"]
    assert "ENGINEER-SUPPLIED" not in json.dumps(chat.messages)

    hint = {"kind": "hint", "text": "keep the percent semantics of discount()"}
    assert client.post(f"/incidents/{iid}/guidance", json=hint).status_code == 201
    review = {"decision": "changes_requested", "reviewer": "ruhan", "patch_sha256": sha,
              "comment": "divide by 100 explicitly"}  # fmt: skip
    assert client.post(f"/incidents/{iid}/review", json=review).status_code == 201
    assert client.get(f"/incidents/{iid}").json()["state"] == "CREATED"

    assert client.post(f"/incidents/{iid}/investigate").status_code == 202
    assert uuid.UUID(iid)  # job ran synchronously in the TestClient
    assert client.get(f"/incidents/{iid}").json()["state"] == "REVIEW_PENDING"
    second = json.dumps(chat.messages[2:])
    assert "ENGINEER-SUPPLIED NOTE (hint" in second and "divide by 100 explicitly" in second
    assert all(g["consumed"] for g in client.get(f"/incidents/{iid}/guidance").json())
    notes = [e for e in client.get(f"/incidents/{iid}/evidence").json()
             if e["kind"] == "engineer_note"]  # fmt: skip
    assert {n["origin"] for n in notes} == {"engineer:hint", "engineer:change_request"}

    approve = {"decision": "approve", "reviewer": "ruhan", "patch_sha256": sha}
    assert client.post(f"/incidents/{iid}/review", json=approve).status_code == 201
    assert client.get(f"/incidents/{iid}").json()["state"] == "CLOSED"
