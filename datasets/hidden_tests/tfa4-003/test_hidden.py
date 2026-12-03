"""Further behaviour the contract promises."""

def _breakdown(shop, figure, typed):
    order = shop.order(shop.product(figure), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": typed})


def test_mixed_case_code_gives_its_reduction(shop):
    body = _breakdown(shop, "40.00", "Bulk20").json()
    assert body["discount_pct"] == 20 and body["goods"] == "32.00"


def test_padded_small_letter_code_is_still_capped(shop):
    body = _breakdown(shop, "10.00", " staff50 ").json()
    assert body["discount_pct"] == 30
