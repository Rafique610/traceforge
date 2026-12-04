"""The reported symptom."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_six_euro_basket_pays_for_delivery(shop):
    assert _quote(shop, "6.00").json()["shipping"] != "0.00"
