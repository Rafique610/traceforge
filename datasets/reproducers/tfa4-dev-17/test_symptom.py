"""The reported symptom."""

def test_orders_are_refused_while_the_broker_is_unreachable(shop):
    item = shop.product("3.00")
    shop.broker.down = True
    assert shop.order(item, 1).status_code == 503
    assert shop.statuses() == ["pending"]
    assert shop.http.get("/health").json()["redis"].startswith("down")
