"""The reported symptom."""

def test_a_quote_can_still_be_produced(shop):
    order = shop.order(shop.product("21.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").status_code == 200
