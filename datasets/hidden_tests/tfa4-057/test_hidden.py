"""Further behaviour the contract promises."""

def _goods(shop, price, code):
    order = shop.order(shop.product(price), 1).json()
    return shop.http.get(f"/orders/{order['id']}/quote", params={"coupon": code}).json()["goods"]


def test_fifty_with_the_bulk_code_becomes_forty(shop):
    assert _goods(shop, "50.00", "BULK20") == "40.00"


def test_a_welcome_discount_keeps_its_cents(shop):
    assert _goods(shop, "12.34", "WELCOME10") == "11.11"
