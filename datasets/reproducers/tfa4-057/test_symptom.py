"""The reported symptom."""

def test_the_bulk_code_takes_a_fifth_off(shop):
    order = shop.order(shop.product("25.50"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote?coupon=bulk20").json()["goods"] == "20.40"
