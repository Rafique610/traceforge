"""The reported symptom."""

def test_three_thousand_starter_calls(desk):
    who = desk.account()
    desk.use(who, 3000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "4.00"
