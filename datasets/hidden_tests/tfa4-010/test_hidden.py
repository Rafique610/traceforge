"""Further behaviour the contract promises."""

def _issued_then(desk, grace, days):
    desk.configure({"BILLING_GRACE_DAYS": grace})
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(days)
    return desk.chase()["sent"]


def test_a_longer_grace_is_respected_to_its_last_day(desk):
    assert _issued_then(desk, "5", 19) == 0


def test_without_grace_the_due_day_itself_is_quiet(desk):
    assert _issued_then(desk, "0", 14) == 0
