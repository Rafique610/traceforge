"""The reported symptom."""

def test_stock_still_drops_by_the_ordered_amount(shop):
    item = shop.product("2.20", units=40)
    shop.order(item, 6)
    assert shop.left(item) == 34
