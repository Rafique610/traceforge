"""Further behaviour the contract promises."""

def _delivery(shop, figure):
    order = shop.order(shop.product(figure), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote").json()["shipping"]


def test_a_large_order_is_delivered_free(shop):
    assert _delivery(shop, "60.00") == "0.00"


def test_the_threshold_itself_is_free(shop):
    assert _delivery(shop, "50.00") == "0.00"
