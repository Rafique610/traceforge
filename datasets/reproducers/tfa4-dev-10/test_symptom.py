"""The reported symptom."""

def test_a_basket_above_the_advertised_amount_ships_free(shop):
    order = shop.order(shop.product("27.50"), 2).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["shipping"] == "0.00"
