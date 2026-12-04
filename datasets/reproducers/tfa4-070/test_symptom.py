"""The reported symptom."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_a_three_euro_item_is_not_delivered_free(shop):
    assert _quote(shop, "3.00").json()["shipping"] == "4.99"
