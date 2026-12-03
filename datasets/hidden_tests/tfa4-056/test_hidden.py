"""Further behaviour the contract promises."""

def _quote(shop, price, **params):
    order = shop.order(shop.product(price), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params).json()


def test_a_round_hundred_carries_the_documented_tax(shop):
    assert _quote(shop, "100.00")["tax"] == "17.00"


def test_a_discounted_amount_rounds_half_up(shop):
    assert _quote(shop, "10.06", coupon="WELCOME10")["goods"] == "9.05"
