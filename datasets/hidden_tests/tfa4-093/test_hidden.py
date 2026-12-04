"""Further behaviour the contract promises."""

def test_twelve_thousand_calls_pay_each_band(desk):
    who = desk.account()
    desk.use(who, 12000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "20.00"


def test_fifteen_hundred_calls_pay_for_five_hundred(desk):
    who = desk.account()
    desk.use(who, 1500)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "1.00"
