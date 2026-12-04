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


def test_the_default_broker_address_is_the_loopback_port(shop, monkeypatch):
    seen = _dialled(shop, monkeypatch, "3.50")
    assert f"{seen['host']}:{seen['port']}" == "localhost:6379"


def test_the_broker_is_on_this_machine(shop, monkeypatch):
    assert _dialled(shop, monkeypatch, "11.00")["host"] in ("localhost", "127.0.0.1")
