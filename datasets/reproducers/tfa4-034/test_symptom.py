"""The reported symptom."""

import logging


def test_the_rejection_warning_states_the_request_and_the_shelf(shop, caplog):
    caplog.set_level(logging.WARNING)
    item = shop.product("6.50", units=4)
    assert shop.order(item, 9).status_code == 409
    assert "wanted 9, 4 left" in caplog.text
