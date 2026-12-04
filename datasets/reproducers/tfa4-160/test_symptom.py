"""The reported behaviour, checked."""


def test_delivery_is_charged_just_below_the_threshold(shop):
    order = shop.order(shop.product("49.99"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["shipping"] == "4.99"
