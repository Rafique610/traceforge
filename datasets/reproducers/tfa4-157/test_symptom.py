"""The reported behaviour, checked."""


def test_tax_on_twenty_three_fifty_is_four(shop):
    order = shop.order(shop.product("23.50"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["tax"] == "4.00"
