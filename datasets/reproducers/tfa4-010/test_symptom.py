"""The reported symptom."""

def test_no_reminder_on_the_final_day_of_grace(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(17)
    assert desk.chase()["sent"] == 0
