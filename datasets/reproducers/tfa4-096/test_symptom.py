"""The reported symptom."""

def test_fifteen_thousand_starter_calls(desk):
    who = desk.account()
    desk.use(who, 15000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "23.00"
