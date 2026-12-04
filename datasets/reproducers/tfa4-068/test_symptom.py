"""The reported symptom."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_small_basket_pays_the_advertised_delivery(shop):
    assert _quote(shop, "12.00").json()["shipping"] == "4.99"
