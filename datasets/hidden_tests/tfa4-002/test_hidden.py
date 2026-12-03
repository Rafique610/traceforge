"""Further behaviour the contract promises."""

import json


def _queued(shop, monkeypatch, figure, count):
    handed = []
    monkeypatch.setattr(shop.broker, "lpush", lambda self, key, value: handed.append(value))
    shop.order(shop.product(figure), count)
    return json.loads(handed[-1])


def test_whole_amounts_keep_their_cents(shop, monkeypatch):
    assert _queued(shop, monkeypatch, "10.00", 2)["total"] == "20.00"


def test_the_queued_amount_is_the_order_total(shop, monkeypatch):
    job = _queued(shop, monkeypatch, "0.35", 3)
    assert job["total"] == "1.05" and isinstance(job["total"], str)
