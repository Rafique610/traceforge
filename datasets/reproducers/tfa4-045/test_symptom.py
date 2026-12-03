"""The reported symptom."""

def test_the_catalogue_lists_products_in_the_order_they_were_added(shop):
    ids = [shop.product(p) for p in ("9.00", "2.00", "5.00")]
    assert [p["id"] for p in shop.http.get("/products").json()] == ids
