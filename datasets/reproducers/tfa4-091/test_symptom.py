"""The reported symptom."""

def test_a_three_week_late_invoice_is_reminded(desk):
    desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(21)
    assert desk.chase()["sent"] == 1
