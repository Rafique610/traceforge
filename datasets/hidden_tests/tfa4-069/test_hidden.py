"""Further behaviour the contract promises."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_twenty_euro_basket_totals_correctly(shop):
    assert _quote(shop, "20.00").json()["grand_total"] == "28.39"


def test_one_cent_below_the_waiver_still_pays(shop):
    assert _quote(shop, "49.99").json()["shipping"] == "4.99"
