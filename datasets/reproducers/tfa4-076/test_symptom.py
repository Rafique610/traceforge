"""The reported symptom."""

import app.queue


def _dialled(shop, monkeypatch, price):
    seen = {}
    plain = shop.broker.__init__

    def opened(self, *args, **kwargs):
        plain(self)
        seen.update(kwargs)

    monkeypatch.setattr(shop.broker, "__init__", opened)
    app.queue.get_client.cache_clear()
    shop.order(shop.product(price), 1)
    app.queue.get_client.cache_clear()
    return seen


def test_the_shop_dials_the_standard_broker_port(shop, monkeypatch):
    assert _dialled(shop, monkeypatch, "2.00")["port"] == 6379
