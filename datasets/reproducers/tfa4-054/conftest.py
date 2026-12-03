"""Test plumbing: runs the real worker loop on in-memory SQLite and a stand-in broker."""

import json
import logging
import sys
from types import SimpleNamespace

import pytest
import worker.main
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from worker.models import Base, Order

PRODUCER_LIST = "orders:confirm"


class Drained(BaseException):
    """Ends the endless loop once the stand-in broker has nothing left."""


class Broker:
    def __init__(self):
        self.lists = {}
        self.keys = {}

    def lpush(self, key, value):
        self.lists.setdefault(key, []).insert(0, value)

    def brpop(self, key, timeout=0):
        if not self.lists.get(key):
            raise Drained
        return key, self.lists[key].pop()

    def set(self, key, value, ex=None):
        self.keys[key] = (value, ex)

    def exists(self, key):
        return int(key in self.keys)

    def ping(self):
        return True


class Rig:
    def __init__(self, engine, broker, monkeypatch):
        self.engine, self.broker, self.monkeypatch = engine, broker, monkeypatch
        self.commit_failures = 0

    def order(self, order_id):
        with Session(self.engine) as s:
            s.add(Order(id=order_id, customer_email="buyer@example.org", status="pending"))
            s.commit()

    def send(self, order_id, amount, target=PRODUCER_LIST):
        job = {
            "job_id": f"job-{order_id}",
            "type": "order_confirmation",
            "order_id": order_id,
            "total": amount,
            "attempt": 0,
        }
        self.broker.lpush(target, json.dumps(job))

    def send_raw(self, text, target=PRODUCER_LIST):
        self.broker.lpush(target, text)

    def run(self, failing_commits=0):
        self.commit_failures = failing_commits

        def maybe_fail(session):
            if self.commit_failures > 0:
                self.commit_failures -= 1
                raise ConnectionError("server closed the connection unexpectedly")

        event.listen(Session, "before_commit", maybe_fail)
        try:
            worker.main.main()
        except Drained:
            pass
        finally:
            event.remove(Session, "before_commit", maybe_fail)

    def status(self, order_id):
        with Session(self.engine) as s:
            return s.get(Order, order_id).status

    def listed(self, key):
        return [x for x in self.broker.lists.get(key, [])]


@pytest.fixture
def rig(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    monkeypatch.setenv("DB_USER", "probe")
    monkeypatch.setenv("DB_PASSWORD", "unused")
    monkeypatch.setenv("BACKOFF_BASE_S", "0")
    worker.main.get_settings.cache_clear()
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    broker = Broker()
    # the client library is imported lazily by the worker: hand it the stand-in instead
    stand_in = SimpleNamespace(Redis=lambda *a, **k: broker)
    monkeypatch.setitem(sys.modules, "redis", stand_in)
    monkeypatch.setattr(worker.main, "create_engine", lambda *a, **k: engine)
    yield Rig(engine, broker, monkeypatch)
