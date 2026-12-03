"""The reported symptom."""

def test_health_reports_a_broker_that_refuses_connections(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "down", True)
    body = shop.http.get("/health").json()
    assert body["redis"].startswith("down")
