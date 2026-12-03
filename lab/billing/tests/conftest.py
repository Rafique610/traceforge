"""In-memory database, a pinned clock and a recording mail stand-in (test-only fakes)."""

from datetime import UTC, datetime

import pytest
from billing.db import get_session
from billing.main import app
from billing.models import Base
from billing.routes.invoices import get_clock, get_sender
from billing.settings import BillingSettings, get_settings
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


class Mailbox:
    def __init__(self):
        self.got: list[int] = []
        self.failures = 0

    async def __call__(self, inv):
        if self.failures:
            self.failures -= 1
            raise OSError("mail relay unavailable")
        self.got.append(inv.id)


class Clock:
    def __init__(self):
        self.now = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)


@pytest.fixture
def cfg():
    return BillingSettings(db_user="u", db_password="p", reminder_backoff_s=0)


@pytest.fixture
def session():
    eng = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(eng)
    with Session(eng, expire_on_commit=False) as s:
        yield s


@pytest.fixture
def mailbox():
    return Mailbox()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(session, cfg, mailbox, clock):
    app.dependency_overrides = {
        get_session: lambda: session,
        get_settings: lambda: cfg,
        get_clock: lambda: lambda: clock.now,
        get_sender: lambda: mailbox,
    }
    yield TestClient(app)
    app.dependency_overrides = {}


@pytest.fixture
def account(client):
    def make(plan="starter", credit="0"):
        r = client.post(
            "/accounts", json={"name": "Acme", "plan": plan, "credit": credit}
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]

    return make


@pytest.fixture
def use(client):
    def send(account_id, quantity, meter="api_calls", event_id=None, at=None):
        body = {
            "event_id": event_id or f"{meter}-{quantity}-{at}",
            "account_id": account_id,
            "meter": meter,
            "quantity": quantity,
            "at": at or "2026-11-15T12:00:00+00:00",
        }
        return client.post("/usage", json=body)

    return send
