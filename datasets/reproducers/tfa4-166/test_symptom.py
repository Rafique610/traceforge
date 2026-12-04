"""The reported behaviour, checked."""


def test_an_order_is_accepted(shop):
    assert shop.order(shop.product("3.00"), 1).status_code == 201
