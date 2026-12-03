"""Further behaviour the contract promises."""

def _percent(shop, price, code):
    order = shop.order(shop.product(price), 1).json()
    url = f"/orders/{order['id']}/quote"
    return shop.http.get(url, params={"coupon": code}).json().get("discount_pct")


def test_the_bulk_code_works(shop):
    assert _percent(shop, "63.00", "BULK20") == 20


def test_the_staff_code_is_capped(shop):
    assert _percent(shop, "18.00", "STAFF50") == 30
