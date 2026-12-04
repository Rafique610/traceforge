"""Further behaviour the contract promises."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_forty_euros_still_pays_for_delivery(shop):
    assert _quote(shop, "40.00").json()["grand_total"] == "51.79"


def test_a_discounted_basket_under_the_waiver_pays(shop):
    assert _quote(shop, "55.00", coupon="WELCOME10").json()["shipping"] != "0.00"
