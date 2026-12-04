"""The reported symptom."""


def test_tax_on_ten_oh_five_rounds_up(shop):
    order = shop.order(shop.product("10.05"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["tax"] == "1.71"
