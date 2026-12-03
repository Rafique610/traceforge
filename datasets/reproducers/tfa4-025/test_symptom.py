"""The reported symptom."""

def test_a_reduced_amount_has_two_decimals(shop):
    order = shop.order(shop.product("3.15"), 1).json()
    body = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "WELCOME10"}).json()
    assert body["goods"] == "2.84"
