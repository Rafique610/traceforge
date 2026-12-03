"""The reported symptom."""

def test_cancelling_keeps_the_rest_of_the_balance(desk):
    who = desk.account(credit="9.00")
    desk.act(desk.invoice(who)["id"], "cancel")
    desk.invoice(who)
    assert desk.invoice(who, "2026-12")["credit"] == "4.00"
