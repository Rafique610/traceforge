"""Further behaviour the contract promises."""

def test_calls_past_the_allowance_pay_only_for_the_excess(desk):
    who = desk.account()
    desk.use(who, 2400)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "2.80"


def test_exactly_the_allowance_costs_only_the_fee(desk):
    who = desk.account()
    desk.use(who, 1000)
    assert desk.invoice(who)["total"] == "6.00"
