"""The reported symptom."""

def test_reported_starter_calls_are_billed(desk):
    who = desk.account()
    desk.use(who, 2400)
    assert desk.invoice(who)["subtotal"] == "7.80"
