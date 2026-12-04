"""The reported symptom."""

import redis


def test_checkout_is_refused_while_the_broker_fails(shop, monkeypatch):
    def fail(*args, **kwargs):
        raise redis.exceptions.ConnectionError("Error -2 connecting to lab_redis:6379. Name or service not known.")

    monkeypatch.setattr(shop.broker, "lpush", fail)
    assert shop.order(shop.product("4.00"), 1).status_code == 503
