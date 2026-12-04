"""The reported symptom."""

from conftest import deployed_environment


def test_a_deployed_invoice_is_in_upper_case_euros(desk):
    desk.configure(deployed_environment())
    assert "EUR" in desk.invoice(desk.account()).values()
