"""The reported symptom."""


def test_a_reminder_goes_out_a_week_after_the_due_date(desk):
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(21)
    assert desk.chase()["sent"] == 1
