"""The reported symptom."""

def test_a_long_overdue_invoice_gets_a_reminder(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(21)
    assert desk.chase()["sent"] == 1
