"""Further behaviour the contract promises."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_thirty_euro_basket_totals_correctly(shop):
    assert _quote(shop, "30.00").json()["grand_total"] == "40.09"


def test_two_small_items_total_correctly(shop):
    assert _quote(shop, "7.50", 2).json()["grand_total"] == "22.54"
