"""The reported symptom."""

def _quote(shop, price, count=1, **params):
    order = shop.order(shop.product(price), count).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params=params)


def test_ten_euros_of_goods_carry_tax(shop):
    assert _quote(shop, "10.00").json()["tax"] == "1.70"
