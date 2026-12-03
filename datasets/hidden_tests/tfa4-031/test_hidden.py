"""Further behaviour the contract promises."""

def _summary(shop, *lines):
    items = [{"product_id": shop.product(p), "quantity": q} for p, q in lines]
    body = {"customer_email": "counts@example.net", "items": items}
    oid = shop.http.post("/orders", json=body).json()["id"]
    return shop.http.get(f"/orders/{oid}/total").json()


def test_two_lines_count_every_piece(shop):
    assert _summary(shop, ("0.80", 2), ("2.00", 5))["item_count"] == 7


def test_the_average_uses_the_piece_count(shop):
    assert _summary(shop, ("0.80", 2), ("2.00", 5))["average_unit_price"] == "1.66"
