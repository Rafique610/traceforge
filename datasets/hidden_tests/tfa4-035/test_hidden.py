"""Further behaviour the contract promises."""

def test_eleven_pieces_are_accepted(shop):
    assert shop.order(shop.product("3.30"), 11).status_code == 201


def test_the_documented_maximum_is_accepted(shop):
    assert shop.order(shop.product("0.15"), 100).status_code == 201
