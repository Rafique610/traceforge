"""Further behaviour the contract promises."""

def test_team_seats_are_counted(desk):
    who = desk.account("team")
    desk.use(who, 4, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "48.00"


def test_metered_transfer_is_charged(desk):
    who = desk.account("metered")
    desk.use(who, 30, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "2.70"
