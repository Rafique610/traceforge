"""Further behaviour the contract promises."""

def test_two_hundred_gigabytes_of_transfer(desk):
    who = desk.account("metered")
    desk.use(who, 200, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "15.00"


def test_one_gigabyte_past_the_first_band(desk):
    who = desk.account("metered")
    desk.use(who, 51, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "4.57"
