"""The reported symptom."""

def test_eight_thousand_metered_calls_get_the_bulk_rate(desk):
    who = desk.account("metered")
    desk.use(who, 8000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "20.00"
