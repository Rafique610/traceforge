"""The reported symptom."""

def test_each_retry_leaves_a_pending_order(shop):
    item = shop.product("14.00")
    shop.broker.down = True
    answers = [shop.order(item, 1).status_code for _ in range(2)]
    assert answers == [503, 503] and shop.statuses() == ["pending", "pending"]
