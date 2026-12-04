"""The reported symptom."""

def test_an_idle_team_month_owes_the_listed_fee(desk):
    assert desk.invoice(desk.account("team"))["subtotal"] == "49.00"
