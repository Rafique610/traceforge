"""Further behaviour the contract promises."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_hundred_euro_basket_totals_with_tax(shop):
    assert _quote(shop, "100.00").json()["grand_total"] == "117.00"


def test_two_items_carry_tax_on_their_sum(shop):
    assert _quote(shop, "6.00", 2).json()["tax"] == "2.04"
