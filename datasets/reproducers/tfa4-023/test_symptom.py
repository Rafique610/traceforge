"""The reported symptom."""

def test_cancelling_gives_the_credit_back(desk):
    who = desk.account("team", credit="4.00")
    desk.act(desk.invoice(who)["id"], "cancel")
    assert desk.invoice(who)["credit"] == "4.00"
