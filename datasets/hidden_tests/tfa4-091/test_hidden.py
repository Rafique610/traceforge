"""Further behaviour the contract promises."""

def test_the_reminder_starts_the_day_after_the_waiting_period(desk):
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(18)
    assert desk.chase() == {"sent": 1, "failed": 0}
