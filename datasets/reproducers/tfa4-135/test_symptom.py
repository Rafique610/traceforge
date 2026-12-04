"""The reported symptom."""


def test_a_quote_with_a_code_is_produced(shop):
    order = shop.order(shop.product("40.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote?coupon=WELCOME10").status_code == 200
