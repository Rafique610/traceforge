"""The reported behaviour, checked."""


def test_three_team_seats_cost_thirty_six(desk):
    who = desk.account("team")
    desk.use(who, 3, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "36.00"
