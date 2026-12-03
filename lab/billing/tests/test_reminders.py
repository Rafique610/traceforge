"""Chasing late invoices (CONTRACT.md: Dunning)."""

from datetime import timedelta

import pytest


@pytest.fixture
def late(client, account, clock):
    """One issued invoice, with the clock moved past its due date and grace days."""
    acct = account()
    inv = client.post(f"/accounts/{acct}/invoices", json={"period": "2026-11"}).json()
    client.post(f"/invoices/{inv['id']}/issue")
    clock.now += timedelta(days=18)
    return inv["id"]


def _pass(client):
    return client.post("/dunning/run").json()


def test_nothing_goes_out_on_the_last_day_of_grace(client, late, clock, mailbox):
    clock.now -= timedelta(days=1)
    assert _pass(client) == {"sent": 0, "failed": 0}
    assert mailbox.got == []


def test_one_message_per_invoice_per_day(client, late, clock, mailbox):
    assert _pass(client) == {"sent": 1, "failed": 0}
    assert _pass(client) == {"sent": 0, "failed": 0}
    clock.now += timedelta(days=1)
    assert _pass(client)["sent"] == 1
    assert mailbox.got == [late, late]


def test_a_short_relay_outage_is_retried(client, late, mailbox):
    mailbox.failures = 2
    assert _pass(client) == {"sent": 1, "failed": 0}


def test_a_long_relay_outage_leaves_the_invoice_waiting(client, late, mailbox):
    mailbox.failures = 3
    assert _pass(client) == {"sent": 0, "failed": 1}
    assert _pass(client) == {"sent": 1, "failed": 0}


def test_settled_invoices_are_left_alone(client, late, mailbox):
    client.post(f"/invoices/{late}/pay")
    assert _pass(client) == {"sent": 0, "failed": 0}
