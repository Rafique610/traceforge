"""The reported behaviour, checked."""


def test_no_reminder_before_the_due_date(desk):
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(10)
    assert desk.chase()["sent"] == 0
