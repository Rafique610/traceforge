"""Further behaviour the contract promises."""

def test_a_larger_half_cent_goes_up(shop):
    order = shop.order(shop.product("14.50"), 1).json()
    assert shop.http.get(f"/orders/{order['id']}/quote").json()["tax"] == "2.47"


def test_a_discounted_half_cent_goes_up(shop):
    order = shop.order(shop.product("10.45"), 1).json()
    url = f"/orders/{order['id']}/quote"
    body = shop.http.get(url, params={"coupon": "WELCOME10"}).json()
    assert body["goods"] == "9.41"
