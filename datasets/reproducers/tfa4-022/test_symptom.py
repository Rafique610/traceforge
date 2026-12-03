"""The reported symptom."""

def test_a_failed_reminder_is_the_one_sent_again(desk):
    desk.configure({"BILLING_REMINDER_ATTEMPTS": "1"})
    first = desk.invoice(desk.account())["id"]
    second = desk.invoice(desk.account())["id"]
    for inv in (first, second):
        desk.act(inv, "issue")
    desk.later(22)
    desk.relay_failures = 1
    desk.chase()
    desk.chase()
    assert sorted(desk.mail) == sorted([first, second])
