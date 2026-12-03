"""Test plumbing: the API on in-memory SQLite, a pinned clock and a stand-in mail relay."""

import logging
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path

import billing
import billing.db
import pytest
from billing.db import get_session
from billing.main import app as api
from billing.models import Base
from billing.routes.invoices import get_clock, get_sender
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


def deployed_environment():
    """The BILLING_* literals the service's deployment files hand to the container."""
    found = {}
    for path in sorted(Path(billing.__file__).parent.glob("*.yaml")):
        text = path.read_text(encoding="utf-8")
        found |= dict(re.findall(r'^\s+(BILLING_[A-Z_]+): "?([^"$\n]+?)"?$', text, re.M))
    return found


class Desk:
    def __init__(self, monkeypatch):
        self.monkeypatch = monkeypatch
        self.http = TestClient(api, raise_server_exceptions=False)
        self.now = datetime(2026, 12, 2, 9, 0, tzinfo=UTC)
        self.mail = []
        self.relay_failures = 0

    def configure(self, values):
        for key, value in values.items():
            self.monkeypatch.setenv(key, value)
        billing.db.get_settings.cache_clear()

    def account(self, plan="starter", credit="0"):
        body = {"name": "Acme", "plan": plan, "credit": credit}
        return self.http.post("/accounts", json=body).json()["id"]

    def use(self, account_id, count, meter="api_calls", at="2026-11-15T12:00:00+00:00"):
        body = {
            "event_id": f"{meter}:{count}:{at}",
            "account_id": account_id,
            "meter": meter,
            "quantity": count,
            "at": at,
        }
        return self.http.post("/usage", json=body)

    def invoice(self, account_id, month="2026-11"):
        return self.http.post(f"/accounts/{account_id}/invoices", json={"period": month}).json()

    def act(self, invoice_id, what):
        return self.http.post(f"/invoices/{invoice_id}/{what}").json()

    def line(self, invoice, label):
        return next(x for x in invoice["lines"] if x["label"] == label)

    def later(self, days):
        self.now += timedelta(days=days)

    def chase(self):
        return self.http.post("/dunning/run").json()

    async def send(self, inv):
        if self.relay_failures > 0:
            self.relay_failures -= 1
            raise OSError("mail relay unavailable")
        self.mail.append(inv.id)


@pytest.fixture
def desk(monkeypatch, caplog):
    caplog.set_level(logging.INFO)
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    Base.metadata.create_all(engine)
    d = Desk(monkeypatch)
    d.configure(
        {
            "BILLING_DB_USER": "probe",
            "BILLING_DB_PASSWORD": "unused",
            "BILLING_REMINDER_BACKOFF_S": "0",
        }
    )
    with Session(engine, expire_on_commit=False) as session:
        api.dependency_overrides = {
            get_session: lambda: session,
            get_clock: lambda: lambda: d.now,
            get_sender: lambda: d.send,
        }
        yield d
        api.dependency_overrides = {}
    billing.db.get_settings.cache_clear()
