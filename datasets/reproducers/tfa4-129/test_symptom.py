"""The reported symptom."""

def test_reported_usage_still_appears_on_the_invoice(desk):
    who = desk.account("metered")
    desk.use(who, 700)
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 700
