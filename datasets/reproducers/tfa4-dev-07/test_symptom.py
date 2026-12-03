"""The reported symptom."""

def test_cancelling_restores_the_original_balance(desk):
    who = desk.account(credit="3.00")
    desk.act(desk.invoice(who)["id"], "cancel")
    assert desk.invoice(who)["credit"] == "3.00"
