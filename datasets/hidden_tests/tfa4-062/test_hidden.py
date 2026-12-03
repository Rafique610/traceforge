"""Further behaviour the contract promises."""

def test_a_busy_starter_month_lists_the_advertised_fee(desk):
    who = desk.account()
    desk.use(who, 3000)
    assert desk.line(desk.invoice(who), "base fee")["amt"] == "5.00"


def test_an_idle_team_month_owes_the_team_fee(desk):
    assert desk.invoice(desk.account("team"))["subtotal"] == "49.00"
