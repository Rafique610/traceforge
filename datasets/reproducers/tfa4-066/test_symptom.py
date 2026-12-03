"""The reported symptom."""

def test_no_reminder_one_day_after_the_payment_date(desk):
    desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(15)
    assert desk.chase()["sent"] == 0
