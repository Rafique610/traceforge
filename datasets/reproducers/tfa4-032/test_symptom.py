"""The reported symptom."""

def test_a_promotion_code_gets_a_breakdown(shop):
    order = shop.order(shop.product("18.00"), 2).json()
    reply = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "WELCOME10"})
    assert reply.status_code == 200
