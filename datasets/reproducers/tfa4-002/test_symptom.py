"""The reported symptom."""

import json


def test_the_queued_amount_keeps_two_decimals(shop, monkeypatch):
    handed = []
    monkeypatch.setattr(shop.broker, "lpush", lambda self, key, value: handed.append(value))
    assert shop.order(shop.product("12.40"), 1).status_code == 201
    assert json.loads(handed[-1])["total"] == "12.40"
