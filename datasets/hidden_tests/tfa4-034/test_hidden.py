"""Further behaviour the contract promises."""

from app import inventory


def test_the_message_reads_request_then_remaining(shop):
    assert str(inventory.OutOfStock(7, 12, 3)) == "product 7: wanted 12, 3 left"


def test_a_single_unit_shortfall(shop, caplog):
    item = shop.product("2.20", units=1)
    shop.order(item, 2)
    assert "wanted 2, 1 left" in caplog.text
