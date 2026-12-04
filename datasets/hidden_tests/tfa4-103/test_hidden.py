"""Further behaviour the contract promises."""

def test_an_idle_metered_month_costs_nothing(desk):
    assert desk.invoice(desk.account("metered"))["total"] == "0.00"
