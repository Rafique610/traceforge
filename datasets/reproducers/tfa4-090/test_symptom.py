"""The reported symptom."""

def test_a_late_invoice_gets_its_reminder(desk):
    desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(20)
    assert desk.chase()["sent"] == 1
