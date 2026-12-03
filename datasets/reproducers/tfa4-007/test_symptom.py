"""The reported symptom."""

def test_calls_past_the_free_allowance_cost_the_card_rate(desk):
    who = desk.account()
    desk.use(who, 1500)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "1.00"
