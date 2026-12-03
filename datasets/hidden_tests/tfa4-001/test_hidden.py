"""Further behaviour the contract promises."""

def _order(shop, *lines):
    items = [{"product_id": shop.product(p), "quantity": q} for p, q in lines]
    body = {"customer_email": "mixed@example.org", "items": items}
    return shop.http.post("/orders", json=body).json()["id"]


def test_mixed_lines_average_over_all_pieces(shop):
    oid = _order(shop, ("1.20", 3), ("6.00", 1))
    assert shop.http.get(f"/orders/{oid}/total").json()["average_unit_price"] == "2.40"


def test_many_pieces_of_one_product(shop):
    oid = _order(shop, ("7.10", 5))
    assert shop.http.get(f"/orders/{oid}/total").json()["average_unit_price"] == "7.10"
