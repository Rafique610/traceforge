"""The reported symptom."""

from sqlalchemy.exc import OperationalError


def _database_gone(shop, monkeypatch, *methods):
    def refuse(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    for name in methods:
        monkeypatch.setattr(shop.session, name, refuse)


def test_a_quote_fails_while_orders_cannot_be_read(shop, monkeypatch):
    order = shop.order(shop.product("19.00"), 2).json()
    _database_gone(shop, monkeypatch, "get")
    assert shop.http.get(f"/orders/{order['id']}/quote").status_code == 500
