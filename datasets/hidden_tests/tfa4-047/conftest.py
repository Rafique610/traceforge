"""Test plumbing: the API on in-memory SQLite with a stand-in broker."""

from decimal import Decimal

import app.db
import pytest
import redis
from app.db import get_session
from app.main import app as api
from app.models import Base, Order, Product
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


class Broker:
    down = False

    def __init__(self, *args, **kwargs):
        self.pushed = []

    def _check(self):
        if Broker.down:
            raise ConnectionError("Error 111 connecting to broker. Connection refused.")

    def lpush(self, key, value):
        self._check()
        self.pushed.append((key, value))

    def ping(self):
        self._check()
        return True

    def exists(self, key):
        self._check()
        return 1


class Shop:
    def __init__(self, session):
        self.session = session
        self.http = TestClient(api, raise_server_exceptions=False)
        self.broker = Broker

    def product(self, price, units=500):
        row = Product(name="Item", price=Decimal(price), stock=units)
        self.session.add(row)
        self.session.commit()
        return row.id

    def order(self, product_id, count):
        body = {
            "customer_email": "buyer@example.org",
            "items": [{"product_id": product_id, "quantity": count}],
        }
        return self.http.post("/orders", json=body)

    def left(self, product_id):
        self.session.expire_all()
        return self.session.get(Product, product_id).stock

    def statuses(self):
        return [o.status for o in self.session.scalars(select(Order))]


@pytest.fixture
def shop(monkeypatch):
    monkeypatch.setenv("DB_USER", "probe")
    monkeypatch.setenv("DB_PASSWORD", "unused")
    monkeypatch.setattr(redis, "Redis", Broker)
    monkeypatch.setattr(Broker, "down", False)
    app.db.get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        api.dependency_overrides = {get_session: lambda: session}
        yield Shop(session)
        api.dependency_overrides = {}
