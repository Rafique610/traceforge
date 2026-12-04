"""The reported symptom."""

def test_an_order_is_accepted_with_the_usual_variables(shop):
    assert shop.order(shop.product("8.00"), 1).status_code == 201
