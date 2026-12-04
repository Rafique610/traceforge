"""Further behaviour the contract promises."""

def test_eleven_thousand_starter_calls(desk):
    who = desk.account()
    desk.use(who, 11000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "19.00"


def test_ten_and_a_half_thousand_starter_calls(desk):
    who = desk.account()
    desk.use(who, 10500)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "18.50"
