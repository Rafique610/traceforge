"""Further behaviour the contract promises."""


def test_the_summary_keeps_its_published_fields(shop):
    order = shop.order(shop.product("4.50"), 5).json()
    body = shop.http.get(f"/orders/{order['id']}/total").json()
    assert body["average_unit_price"] == "4.50" and body["item_count"] == 5
