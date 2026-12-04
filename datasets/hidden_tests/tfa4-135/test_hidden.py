"""Further behaviour the contract promises."""


def test_the_ceiling_still_applies(shop):
    order = shop.order(shop.product("60.00"), 1).json()
    body = shop.http.get(f"/orders/{order['id']}/quote?coupon=STAFF50").json()
    assert body["discount_pct"] == 30


def test_an_unknown_code_is_still_refused(shop):
    order = shop.order(shop.product("60.00"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote?coupon=NOPE").status_code == 404
