"""The reported symptom."""

def test_the_detail_total_matches_the_confirmation(shop):
    created = shop.order(shop.product("4.00"), 3).json()
    assert shop.http.get(f"/orders/{created['id']}").json()["total"] == created["total"]
