"""Further behaviour the contract promises."""


def test_a_team_invoice_is_in_euros_too(desk):
    assert "EUR" in desk.invoice(desk.account("team")).values()
