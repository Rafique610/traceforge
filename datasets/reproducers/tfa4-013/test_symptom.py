"""The reported symptom."""

def test_an_invoice_past_its_term_and_grace_is_chased(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(18)
    assert desk.chase()["sent"] == 1
