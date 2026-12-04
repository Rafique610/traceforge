"""Further behaviour the contract promises."""

def test_three_seats_are_charged_per_seat(desk):
    who = desk.account("team")
    desk.use(who, 3, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "36.00"


def test_a_team_month_with_storage_totals(desk):
    who = desk.account("team")
    desk.use(who, 1, meter="seats")
    desk.use(who, 200, meter="storage_gb")
    assert desk.invoice(who)["total"] == "92.40"
