"""The reported symptom."""

def test_a_dozen_units_is_not_reported_for_reorder(shop):
    shop.product("5.00", units=12)
    assert shop.http.get("/products/low-stock").json() == []
