"""The reported symptom."""

from sqlalchemy.exc import OperationalError


def _database_gone(shop, monkeypatch, *methods):
    def refuse(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    for name in methods:
        monkeypatch.setattr(shop.session, name, refuse)


def test_the_health_page_names_the_database_as_down(shop, monkeypatch):
    _database_gone(shop, monkeypatch, "execute")
    assert shop.http.get("/health").json()["db"] == "down: OperationalError"
