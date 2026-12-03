"""Further behaviour the contract promises."""

KEY = ":".join(["worker", "heartbeat"])


def test_health_is_ok_with_a_live_worker(shop, monkeypatch):
    monkeypatch.setattr(shop.broker, "exists", lambda self, key: int(key == KEY))
    assert shop.http.get("/health").status_code == 200


def test_the_probe_asks_for_the_worker_key(shop, monkeypatch):
    asked = []
    monkeypatch.setattr(shop.broker, "exists", lambda self, key: asked.append(key) or 0)
    shop.http.get("/health")
    assert asked == [KEY]
