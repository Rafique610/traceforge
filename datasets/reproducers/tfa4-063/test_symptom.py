"""The reported symptom."""

def test_a_thousand_metered_calls_use_the_entry_rate(desk):
    who = desk.account("metered")
    desk.use(who, 1000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "3.00"
