"""The reported symptom."""

from sqlalchemy.exc import OperationalError


def test_the_shop_fails_while_the_database_fails(shop, monkeypatch):
    order = shop.order(shop.product("4.00"), 1).json()
    def fail(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception('FATAL:  password authentication failed for user "shop"'))

    monkeypatch.setattr(shop.session, "get", fail)
    assert shop.http.get(f"/orders/{order['id']}").status_code == 500
