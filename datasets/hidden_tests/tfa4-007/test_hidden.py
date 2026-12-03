"""Further behaviour the contract promises."""

def test_three_steps_each_charge_their_own_slice(desk):
    who = desk.account()
    desk.use(who, 12000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "20.00"


def test_metered_transfer_past_the_first_step(desk):
    who = desk.account("metered")
    desk.use(who, 80, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "6.60"
