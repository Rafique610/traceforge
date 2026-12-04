"""Further behaviour the contract promises."""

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


def test_the_dialled_address_is_the_documented_one(shop, monkeypatch):
    seen = _dialled(shop, monkeypatch, "5.25")
    assert f"{seen['host']}:{seen['port']}" == "localhost:6379"
