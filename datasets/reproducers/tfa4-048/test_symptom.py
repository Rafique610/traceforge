"""The reported symptom."""

def test_a_running_worker_is_reported_healthy(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "exists", lambda self, key: int(key == "worker:heartbeat"))
    assert shop.http.get("/health").json()["worker"] == "ok"
