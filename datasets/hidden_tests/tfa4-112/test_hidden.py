"""Further behaviour the contract promises."""

def test_a_fresh_install_taxes_a_team_month(desk):
    assert desk.invoice(desk.account("team"))["tax"] == "9.80"
