"""Further behaviour the contract promises."""

def test_two_team_seats_total(desk):
    who = desk.account("team")
    desk.use(who, 2, meter="seats")
    assert desk.invoice(who)["total"] == "87.60"
