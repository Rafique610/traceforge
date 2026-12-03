"""Further behaviour the contract promises."""

def test_a_large_balance_is_restored_exactly(desk):
    who = desk.account("team", credit="20.00")
    desk.act(desk.invoice(who)["id"], "cancel")
    assert desk.invoice(who)["credit"] == "20.00"


def test_cancelling_never_creates_credit(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "cancel")
    assert desk.invoice(who)["credit"] == "0.00"
