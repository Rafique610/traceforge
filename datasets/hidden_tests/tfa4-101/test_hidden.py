"""Further behaviour the contract promises."""

def test_twenty_thousand_metered_calls(desk):
    who = desk.account("metered")
    desk.use(who, 20000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "50.00"


def test_six_thousand_metered_calls(desk):
    who = desk.account("metered")
    desk.use(who, 6000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "15.00"
