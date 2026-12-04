"""The reported symptom."""

def test_extra_starter_calls_are_charged(desk):
    who = desk.account()
    desk.use(who, 2400)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "2.80"
