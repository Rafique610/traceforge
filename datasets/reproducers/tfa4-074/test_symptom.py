"""The reported symptom."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_welcome_code_quote_is_answered(shop):
    assert _quote(shop, "30.00", coupon="WELCOME10").status_code == 200
