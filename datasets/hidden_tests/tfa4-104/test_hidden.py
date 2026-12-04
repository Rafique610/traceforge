"""Further behaviour the contract promises."""

def test_two_team_seats_are_billed(desk):
    who = desk.account("team")
    desk.use(who, 2, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "24.00"
