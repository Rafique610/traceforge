"""The reported symptom."""

def test_a_quiet_starter_month_still_owes_the_monthly_fee(desk):
    assert desk.invoice(desk.account())["total"] == "6.00"
