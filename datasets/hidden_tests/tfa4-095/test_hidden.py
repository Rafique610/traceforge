"""Further behaviour the contract promises."""

def test_twelve_thousand_calls_reach_the_last_band(desk):
    who = desk.account()
    desk.use(who, 12000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "20.00"


def test_a_hundred_extra_calls(desk):
    who = desk.account()
    desk.use(who, 1100)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "0.20"
