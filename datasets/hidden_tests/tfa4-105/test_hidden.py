"""Further behaviour the contract promises."""

def test_seventy_gigabytes_of_transfer(desk):
    who = desk.account("metered")
    desk.use(who, 70, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "5.90"


def test_exactly_the_first_band(desk):
    who = desk.account("metered")
    desk.use(who, 50, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "4.50"
