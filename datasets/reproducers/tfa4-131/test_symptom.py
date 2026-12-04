"""The reported symptom."""

def test_a_cancelled_draft_still_returns_its_credit(desk):
    who = desk.account(credit="4.00")
    first = desk.invoice(who)
    desk.act(first["id"], "cancel")
    assert desk.invoice(who)["credit"] == "4.00"
