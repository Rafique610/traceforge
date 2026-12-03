"""The reported symptom."""

def test_an_ignored_reminder_is_repeated_the_next_day(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(20)
    desk.chase()
    desk.later(1)
    assert desk.chase()["sent"] == 1
