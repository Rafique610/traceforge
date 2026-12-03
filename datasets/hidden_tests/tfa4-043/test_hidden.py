"""Further behaviour the contract promises."""

def test_three_days_three_reminders(desk):
    who = desk.account("team")
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(23)
    for _ in range(3):
        desk.chase()
        desk.later(1)
    assert len(desk.mail) == 3


def test_still_once_per_day(desk):
    who = desk.account("metered")
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(27)
    desk.chase()
    desk.chase()
    assert len(desk.mail) == 1
