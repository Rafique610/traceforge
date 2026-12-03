"""Against the running billing stack (see compose.yaml); not part of the visible suite."""

import uuid

import httpx
import pytest

pytestmark = pytest.mark.integration
BASE = "http://127.0.0.1:8200"


def test_an_account_can_be_metered_and_billed_end_to_end():
    with httpx.Client(base_url=BASE, timeout=10) as http:
        acct = http.post("/accounts", json={"name": "smoke", "plan": "starter"}).json()
        event = {
            "event_id": uuid.uuid4().hex,
            "account_id": acct["id"],
            "meter": "api_calls",
            "quantity": 3000,
            "at": "2026-11-15T12:00:00+00:00",
        }
        assert http.post("/usage", json=event).status_code == 201
        inv = http.post(f"/accounts/{acct['id']}/invoices", json={"period": "2026-11"})
        assert inv.json()["total"] == "10.80"
