"""Further behaviour the contract promises."""

def test_an_expired_heartbeat_degrades_the_service(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "exists", lambda self, key: False)
    assert shop.http.get("/health").json()["status"] == "degraded"


def test_the_probe_reads_the_heartbeat_key(shop, monkeypatch):
    asked = []
    monkeypatch.setattr(shop.broker, "exists", lambda self, key: asked.append(key) or 1)
    shop.http.get("/health")
    assert "worker:heartbeat" in asked
