"""The reported symptom."""

from conftest import deployed_environment


def test_a_deployed_invoice_is_due_in_two_weeks(desk):
    desk.configure(deployed_environment())
    inv = desk.invoice(desk.account())
    assert desk.act(inv["id"], "issue")["due_on"] == "2026-12-16"
