"""The reported symptom."""

def test_tax_on_a_ten_euro_item_is_seventeen_percent(shop):
    order = shop.order(shop.product("10.01"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["tax"] == "1.70"
