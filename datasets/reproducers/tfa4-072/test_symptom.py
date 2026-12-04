"""The reported symptom."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_the_staff_code_is_held_to_the_policy_limit(shop):
    assert _quote(shop, "40.00", coupon="STAFF50").json()["discount_pct"] == 30
