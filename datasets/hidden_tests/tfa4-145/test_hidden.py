"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_a_deployed_metered_invoice_is_in_euros(desk):
    desk.configure(deployed_environment())
    assert "USD" not in desk.invoice(desk.account("metered")).values()
