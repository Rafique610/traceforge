"""Further behaviour the contract promises."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_the_bulk_code_applies(shop):
    assert _quote(shop, "64.00", coupon="BULK20").json()["discount_pct"] == 20


def test_an_unknown_code_is_still_not_found(shop):
    assert _quote(shop, "9.00", coupon="NOPE").status_code == 404
