"""The reported symptom."""

def test_usage_inside_the_allowance_costs_only_the_fee(desk):
    who = desk.account()
    desk.use(who, 900)
    assert desk.invoice(who)["total"] == "6.00"
