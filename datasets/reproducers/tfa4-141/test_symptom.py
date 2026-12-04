"""The reported symptom."""


def test_an_invoice_without_deployment_settings_is_in_euros(desk):
    assert "EUR" in desk.invoice(desk.account()).values()
