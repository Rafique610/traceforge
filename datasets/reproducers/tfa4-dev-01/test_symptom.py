"""The reported symptom."""

def test_tax_on_a_half_cent_amount_goes_up(shop):
    order = shop.order(shop.product("2.50"), 1).json()
    body = shop.http.get(f"/orders/{order['id']}/quote").json()
    assert body["tax"] == "0.43"
