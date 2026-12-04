"""The reported behaviour, checked."""


def test_stock_goes_down_by_what_was_ordered(shop):
    pid = shop.product("5.00", units=4)
    shop.order(pid, 1)
    shop.order(pid, 1)
    assert shop.left(pid) == 2
