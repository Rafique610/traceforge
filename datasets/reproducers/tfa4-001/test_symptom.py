"""The reported symptom."""

def test_per_piece_figure_matches_the_shelf_figure(shop):
    order = shop.order(shop.product("2.50"), 4).json()
    body = shop.http.get(f"/orders/{order['id']}/total").json()
    assert body["average_unit_price"] == "2.50"
