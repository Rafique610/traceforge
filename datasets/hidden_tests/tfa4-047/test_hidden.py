"""Further behaviour the contract promises."""

def test_two_lines_with_several_pieces(shop):
    items = [{"product_id": shop.product("2.25"), "quantity": 4},
             {"product_id": shop.product("10.00"), "quantity": 2}]
    oid = shop.http.post("/orders", json={"customer_email": "detail@example.net", "items": items}).json()["id"]
    assert shop.http.get(f"/orders/{oid}").json()["total"] == "29.00"


def test_detail_rounds_like_the_summary(shop):
    created = shop.order(shop.product("0.35"), 7).json()
    assert shop.http.get(f"/orders/{created['id']}").json()["total"] == "2.45"
