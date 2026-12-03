"""The reported symptom."""

def test_five_team_seats_cost_five_times_the_seat_rate(desk):
    who = desk.account("team")
    desk.use(who, 5, meter="seats")
    assert desk.line(desk.invoice(who), "seats")["amt"] == "60.00"
