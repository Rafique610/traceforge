"""Further behaviour the contract promises."""

def test_team_balance_survives_a_cancellation(desk):
    who = desk.account("team", credit="70.00")
    desk.act(desk.invoice(who)["id"], "cancel")
    desk.invoice(who)
    assert desk.invoice(who, "2026-12")["credit"] == "21.00"


def test_two_cancellations_in_a_row_lose_nothing(desk):
    who = desk.account(credit="12.50")
    for _ in range(2):
        desk.act(desk.invoice(who)["id"], "cancel")
    assert desk.invoice(who)["credit"] == "5.00"
    assert desk.invoice(who, "2026-12")["credit"] == "5.00"
