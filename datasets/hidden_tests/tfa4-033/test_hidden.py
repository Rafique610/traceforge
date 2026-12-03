"""Further behaviour the contract promises."""

def test_an_unreachable_broker_degrades_the_service(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "down", True)
    reply = shop.http.get("/health")
    assert reply.status_code == 503 and reply.json()["status"] == "degraded"


def test_the_probe_names_the_failure(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "down", True)
    assert shop.http.get("/health").json()["redis"] == "down: ConnectionError"
