"""The reported behaviour, checked."""


def test_a_configured_code_still_works(shop):
    order = shop.order(shop.product("20.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote?coupon=WELCOME10").status_code == 200
