"""The reported symptom."""

def test_a_small_order_pays_for_delivery(shop):
    order = shop.order(shop.product("12.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["shipping"] == "4.99"
