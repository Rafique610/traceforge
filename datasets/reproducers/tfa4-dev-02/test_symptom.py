"""The reported symptom."""

def test_the_last_units_can_be_bought(shop):
    item = shop.product("6.00", units=4)
    assert shop.order(item, 4).status_code == 201
