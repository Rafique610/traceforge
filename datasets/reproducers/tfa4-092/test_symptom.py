"""The reported symptom."""

def test_calls_inside_the_allowance_are_free(desk):
    who = desk.account()
    desk.use(who, 800)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "0.00"
