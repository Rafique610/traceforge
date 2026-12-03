"""Further behaviour the contract promises."""

def _delivery(shop, price, count):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote").json()["shipping"]


def test_reaching_the_amount_exactly_is_enough(shop):
    assert _delivery(shop, "25.00", 2) == "0.00"


def test_one_cent_short_still_pays(shop):
    assert _delivery(shop, "49.99", 1) == "4.99"
