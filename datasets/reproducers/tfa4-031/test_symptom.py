"""The reported symptom."""

def test_piece_count_on_the_summary(shop):
    order = shop.order(shop.product("1.75"), 6).json()
    body = shop.http.get(f"/orders/{order['id']}/total").json()
    assert body["item_count"] == 6
