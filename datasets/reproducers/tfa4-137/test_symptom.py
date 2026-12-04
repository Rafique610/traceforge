"""The reported symptom."""


def test_the_summary_of_an_order_opens(shop):
    order = shop.order(shop.product("2.00"), 3).json()
    assert shop.http.get(f"/orders/{order['id']}/total").status_code == 200
