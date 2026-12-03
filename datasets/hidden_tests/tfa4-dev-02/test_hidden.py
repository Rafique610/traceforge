"""Further behaviour the contract promises."""

def test_buying_out_a_shelf_leaves_it_empty(shop):
    item = shop.product("1.20", units=7)
    assert shop.order(item, 7).status_code == 201
    assert shop.left(item) == 0


def test_asking_for_more_than_there_is_changes_nothing(shop):
    item = shop.product("1.20", units=6)
    assert shop.order(item, 9).status_code == 409
    assert shop.left(item) == 6
