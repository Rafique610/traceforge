"""The reported symptom."""

def test_a_reminder_still_names_its_invoice(desk):
    inv = desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(40)
    desk.chase()
    assert desk.mail == [inv["id"]]
