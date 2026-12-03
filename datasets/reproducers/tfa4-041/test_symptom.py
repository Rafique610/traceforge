"""The reported symptom."""

def test_reported_calls_appear_on_the_invoice(desk):
    who = desk.account()
    desk.use(who, 2400)
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 2400
