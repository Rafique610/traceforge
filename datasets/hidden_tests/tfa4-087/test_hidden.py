"""Further behaviour the contract promises."""

def test_a_team_seat_month_totals_with_a_fifth_in_tax(desk):
    who = desk.account("team")
    desk.use(who, 1, meter="seats")
    assert desk.invoice(who)["total"] == "73.20"
