"""Further behaviour the contract promises."""

def test_every_order_uses_the_plural_list(shop, monkeypatch):
    lists = []
    monkeypatch.setattr(shop.broker, "lpush", lambda self, key, value: lists.append(key))
    item = shop.product("9.00")
    shop.order(item, 1)
    shop.order(item, 2)
    assert [k.split(":") for k in lists] == [["orders", "confirm"], ["orders", "confirm"]]
