"""Usage intake, invoices and their states through the HTTP API."""

import pytest


def _bill(client, account_id, period="2026-11"):
    return client.post(f"/accounts/{account_id}/invoices", json={"period": period})


def test_a_resent_event_is_counted_only_once(client, account, use):
    acct = account()
    assert use(acct, 3000, event_id="e1").status_code == 201
    again = use(acct, 3000, event_id="e1")
    assert (again.status_code, again.json()) == (200, {"accepted": False})
    assert _bill(client, acct).json()["lines"][1]["qty"] == 3000


def test_two_accounts_may_reuse_an_event_identifier(account, use):
    assert use(account(), 1, event_id="same").status_code == 201
    assert use(account(), 1, event_id="same").status_code == 201


def test_month_edges_are_half_open_in_universal_time(client, account, use):
    acct = account()
    use(acct, 1, at="2026-11-01T00:00:00+00:00")
    use(acct, 2, at="2026-11-30T23:59:59+00:00")
    use(acct, 4, at="2026-12-01T00:00:00+00:00")
    use(acct, 8, at="2026-12-01T01:00:00+02:00")
    use(acct, 16, at="2026-10-31T23:59:59+00:00")
    assert _bill(client, acct).json()["lines"][1]["qty"] == 11


def test_totals_apply_credit_before_tax(client, account, use):
    acct = account(credit="4.00")
    use(acct, 3000)
    inv = _bill(client, acct).json()
    assert (inv["subtotal"], inv["credit"], inv["tax"], inv["total"]) == (
        "9.00",
        "4.00",
        "1.00",
        "6.00",
    )
    assert inv["currency"] == "EUR" and inv["status"] == "draft"


def test_leftover_credit_stays_for_the_following_month(client, account):
    acct = account(credit="8.00")
    assert _bill(client, acct, "2026-10").json()["credit"] == "5.00"
    assert _bill(client, acct, "2026-11").json()["credit"] == "3.00"


def test_a_month_is_billed_once_until_the_earlier_invoice_is_dropped(client, account):
    acct = account(credit="2.00")
    first = _bill(client, acct).json()
    assert _bill(client, acct).status_code == 409
    assert client.post(f"/invoices/{first['id']}/cancel").json()["status"] == "cancelled"
    assert _bill(client, acct).json()["credit"] == "2.00"


def test_state_changes_follow_the_documented_order(client, account):
    inv = _bill(client, account()).json()["id"]
    assert client.post(f"/invoices/{inv}/pay").status_code == 409
    issued = client.post(f"/invoices/{inv}/issue").json()
    assert (issued["status"], issued["due_on"]) == ("issued", "2026-12-16")
    assert client.post(f"/invoices/{inv}/issue").status_code == 409
    assert client.post(f"/invoices/{inv}/pay").json()["status"] == "paid"
    assert client.post(f"/invoices/{inv}/cancel").status_code == 409


@pytest.mark.parametrize(
    "change",
    [{"quantity": 0}, {"at": "2026-11-15T12:00:00"}, {"event_id": ""}],
)
def test_malformed_events_are_rejected(client, account, change):
    body = {
        "event_id": "x",
        "account_id": account(),
        "meter": "api_calls",
        "quantity": 1,
        "at": "2026-11-15T12:00:00+00:00",
    }
    assert client.post("/usage", json=body | change).status_code == 422


def test_unknown_things_and_bad_months_get_clear_codes(client, account, use):
    assert use(999, 1).status_code == 404
    assert client.get("/invoices/999").status_code == 404
    assert _bill(client, 999).status_code == 404
    assert _bill(client, account(), "2026-13").status_code == 422
    r = client.post("/accounts", json={"name": "A", "plan": "gold"})
    assert r.status_code == 422
    assert client.get("/health/live").json() == {"status": "ok"}
