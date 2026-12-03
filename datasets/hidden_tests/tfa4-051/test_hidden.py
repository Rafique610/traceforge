"""Further behaviour the contract promises."""

def test_two_seats_on_the_team_plan_are_taxed_once(desk):
    who = desk.account("team")
    desk.use(who, 2, meter="seats")
    assert desk.invoice(who)["tax"] == "14.60"


def test_tax_follows_the_credit_into_the_total(desk):
    assert desk.invoice(desk.account(credit="2.00"))["total"] == "3.60"
