"""Further behaviour the contract promises."""

def test_the_shipped_waiting_period_holds_to_its_last_day(desk):
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(17)
    assert desk.chase() == {"sent": 0, "failed": 0}


def test_a_longer_waiting_period_delays_the_first_reminder(desk):
    desk.configure({"BILLING_GRACE_DAYS": "10"})
    desk.act(desk.invoice(desk.account("metered"))["id"], "issue")
    desk.later(20)
    assert desk.mail == []
