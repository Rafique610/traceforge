"""Further behaviour the contract promises."""

def test_transfer_past_the_first_band_is_cheaper(desk):
    who = desk.account("metered")
    desk.use(who, 70, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "5.90"


def test_october_calls_stay_out_of_november(desk):
    who = desk.account()
    desk.use(who, 5000, at="2026-10-05T09:00:00+00:00")
    desk.use(who, 1500)
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 1500
