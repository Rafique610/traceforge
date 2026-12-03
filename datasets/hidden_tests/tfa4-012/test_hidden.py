"""Further behaviour the contract promises."""

def test_starter_calls_just_past_the_allowance(desk):
    who = desk.account()
    desk.use(who, 1003)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "0.01"


def test_metered_half_cent_on_a_larger_batch(desk):
    who = desk.account("metered")
    desk.use(who, 3335)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "10.01"
