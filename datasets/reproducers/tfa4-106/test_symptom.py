"""The reported symptom."""

from conftest import deployed_environment


def test_deployed_tax_on_a_quiet_starter_month(desk):
    desk.configure(deployed_environment())
    assert desk.invoice(desk.account())["tax"] == "1.00"
