"""The reported symptom."""

def test_a_code_in_small_letters_is_accepted(shop):
    order = shop.order(shop.product("20.00"), 1).json()
    reply = shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": "welcome10"})
    assert reply.status_code == 200
