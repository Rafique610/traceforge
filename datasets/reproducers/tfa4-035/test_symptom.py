"""The reported symptom."""

def test_a_bulk_line_of_forty_pieces_is_accepted(shop):
    assert shop.order(shop.product("0.45"), 40).status_code == 201
