"""The reported symptom."""

def test_a_metered_month_costs_only_its_usage(desk):
    who = desk.account("metered")
    desk.use(who, 1000)
    assert desk.invoice(who)["subtotal"] == "3.00"
