"""Further behaviour the contract promises."""

def test_three_customers_each_get_exactly_one_reminder(desk):
    desk.configure({"BILLING_REMINDER_ATTEMPTS": "1"})
    ids = [desk.invoice(desk.account(plan))["id"] for plan in ("team", "metered", "starter")]
    for inv in ids:
        desk.act(inv, "issue")
    desk.later(26)
    desk.relay_failures = 1
    desk.chase()
    desk.chase()
    assert len(desk.mail) == len(set(desk.mail)) == 3
