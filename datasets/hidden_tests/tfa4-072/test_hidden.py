"""Further behaviour the contract promises."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_eighty_euros_with_the_staff_code(shop):
    assert _quote(shop, "80.00", coupon="staff50").json()["goods"] == "56.00"


def test_twenty_euros_with_the_staff_code(shop):
    assert _quote(shop, "20.00", coupon=" STAFF50 ").json()["grand_total"] == "21.37"
