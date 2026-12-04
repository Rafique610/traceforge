"""The reported symptom."""

def test_the_confirmation_lands_where_the_worker_listens(shop, monkeypatch):
    lists = []
    monkeypatch.setattr(shop.broker, "lpush", lambda self, key, value: lists.append(key))
    shop.order(shop.product("4.00"), 1)
    assert lists == ["orders:confirm"]
