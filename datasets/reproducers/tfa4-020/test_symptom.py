"""The reported symptom."""

def test_health_notices_a_stopped_worker(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "exists", lambda self, key: 0)
    reply = shop.http.get("/health")
    assert reply.status_code == 503 and reply.json()["worker"] == "missing"
