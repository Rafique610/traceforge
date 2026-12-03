"""Further behaviour the contract promises."""

def _breakdown(shop, figure, typed):
    order = shop.order(shop.product(figure), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": typed}).json()


def test_small_amount_with_ten_percent_off(shop):
    assert _breakdown(shop, "0.99", "WELCOME10")["goods"] == "0.89"


def test_capped_reduction_rounds_half_up(shop):
    body = _breakdown(shop, "5.55", "STAFF50")
    assert body["goods"] == "3.89" and body["grand_total"] == "9.54"
