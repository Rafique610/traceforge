"""Further behaviour the contract promises."""


def test_a_hundred_gigabytes_of_transfer_cost_eight(desk):
    who = desk.account("metered")
    desk.use(who, 100, meter="egress_gb")
    assert desk.invoice(who)["lines"][-1]["amt"] == "8.00"
