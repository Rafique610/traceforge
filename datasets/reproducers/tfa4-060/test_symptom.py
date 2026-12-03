"""The reported symptom."""

def test_a_team_seat_with_some_prepaid_balance(desk):
    who = desk.account("team", credit="20.00")
    desk.use(who, 1, meter="seats")
    assert desk.invoice(who)["total"] == "49.20"
