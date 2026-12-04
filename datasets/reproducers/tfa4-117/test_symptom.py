"""The reported symptom."""

from sqlalchemy.exc import OperationalError


def _database_gone(shop, monkeypatch, *methods):
    def refuse(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    for name in methods:
        monkeypatch.setattr(shop.session, name, refuse)


def test_checkout_fails_while_products_cannot_be_read(shop, monkeypatch):
    item = shop.product("6.50")
    _database_gone(shop, monkeypatch, "get")
    assert shop.order(item, 1).status_code == 500
