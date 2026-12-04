"""Further behaviour the contract promises."""

def test_a_team_seat_month_includes_tax_in_the_total(desk):
    who = desk.account("team")
    desk.use(who, 1, meter="seats")
    assert desk.invoice(who)["total"] == "73.20"


def test_starter_usage_is_taxed(desk):
    who = desk.account()
    desk.use(who, 2000)
    assert desk.invoice(who)["tax"] == "1.40"
