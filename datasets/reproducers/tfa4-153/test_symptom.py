"""The reported symptom."""

from sqlalchemy.exc import OperationalError


def test_the_shop_fails_while_the_database_fails(shop, monkeypatch):
    pid = shop.product("4.00")
    def fail(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception('cannot execute INSERT in a read-only transaction'))

    monkeypatch.setattr(shop.session, "commit", fail)
    assert shop.order(pid, 1).status_code == 500
