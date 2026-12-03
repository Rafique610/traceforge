"""The reported symptom."""

def test_a_current_code_is_accepted(shop):
    order = shop.order(shop.product("40.00"), 1).json()
    url = f"/orders/{order['id']}/quote"
    r = shop.http.get(url, params={"coupon": "WELCOME10"})
    assert r.status_code == 200 and r.json()["discount_pct"] == 10
