"""Further behaviour the contract promises."""

def test_unused_credit_carries_into_the_next_month(desk):
    who = desk.account(credit="12.00")
    desk.invoice(who)
    assert desk.invoice(who, "2026-12")["credit"] == "5.00"


def test_team_plan_spends_only_its_base_fee(desk):
    who = desk.account("team", credit="60.00")
    assert desk.invoice(who)["credit"] == "49.00"
