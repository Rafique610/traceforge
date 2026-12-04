"""The reported symptom."""

def test_an_order_is_still_accepted(shop):
    assert shop.order(shop.product("4.40"), 3).status_code == 201
