"""Further behaviour the contract promises."""

def _reported(shop):
    return [row["id"] for row in shop.http.get("/products/low-stock").json()]


def test_only_the_nearly_empty_shelf_is_reported(shop):
    scarce = shop.product("1.00", units=2)
    shop.product("1.00", units=25)
    assert _reported(shop) == [scarce]


def test_four_units_are_enough_stock(shop):
    shop.product("8.00", units=4)
    assert _reported(shop) == []
