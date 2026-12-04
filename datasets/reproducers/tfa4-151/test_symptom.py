"""The reported symptom."""

import redis


def test_checkout_is_refused_while_the_broker_fails(shop, monkeypatch):
    def fail(*args, **kwargs):
        raise redis.exceptions.ReadOnlyError("You can't write against a read only replica.")

    monkeypatch.setattr(shop.broker, "lpush", fail)
    assert shop.order(shop.product("4.00"), 1).status_code == 503
