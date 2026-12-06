"""Permission requests in the product: audit trail, engineer decision API, DbBroker."""

import threading
import time
import uuid

from tests.agent.test_permissions import cfg_diag, hit, tc
from traceforge.agent import permissions as pm


def _request():
    t = tc([hit()])
    return pm.config_request(t, cfg_diag(), hit())


def test_db_broker_waits_for_the_engineer_and_api_binds_the_hash(client, session_factory):
    from traceforge.permission_api import DbBroker

    inc = client.post(
        "/incidents", json={"symptom": "no tax on invoices", "service": "billing"}
    ).json()
    iid = uuid.UUID(inc["id"])
    req, result = _request(), {}
    broker = DbBroker(session_factory, iid, timeout_s=10, poll_s=0.05)
    th = threading.Thread(target=lambda: result.update(d=broker.decide(req)))
    th.start()
    for _ in range(100):
        rows = client.get(f"/incidents/{iid}/permissions").json()
        if rows:
            break
        time.sleep(0.05)
    [row] = rows
    assert row["status"] == "pending" and row["request"]["config_key"] == "billing.tax_rate"
    assert client.get("/permissions/pending").json()[0]["request_id"] == req.id
    url = f"/incidents/{iid}/permissions/{req.id}/decision"
    stale = client.post(
        url, json={"decision": "approve", "request_sha256": "0" * 64, "reviewer": "ana"}
    )
    assert stale.status_code == 409  # approval must name the exact request it saw
    ok = client.post(
        url,
        json={"decision": "approve", "request_sha256": row["request_sha256"], "reviewer": "ana"},
    )
    assert ok.status_code == 201
    th.join(5)
    assert result["d"].approved and result["d"].by == "reviewer:ana"
    again = client.post(
        url, json={"decision": "reject", "request_sha256": row["request_sha256"], "reviewer": "ana"}
    )
    assert again.status_code == 409  # decided once, never re-decided
    events = [e["event_type"] for e in client.get(f"/incidents/{iid}/events").json()]
    assert events[-2:] == ["permission_requested", "permission_decided"]
    assert client.get("/permissions/pending").json() == []


def test_db_broker_times_out_as_rejected(client, session_factory):
    from traceforge.permission_api import DbBroker

    inc = client.post("/incidents", json={"symptom": "x happens", "service": "billing"}).json()
    d = DbBroker(session_factory, uuid.UUID(inc["id"]), timeout_s=0.1, poll_s=0.02).decide(
        _request()
    )
    assert not d.approved and d.by == "timeout"
    [row] = client.get(f"/incidents/{inc['id']}/permissions").json()
    assert row["status"] == "expired"
