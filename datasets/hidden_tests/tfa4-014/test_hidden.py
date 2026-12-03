"""Further behaviour the contract promises."""

def test_every_overdue_customer_is_chased(desk):
    for plan in ("team", "metered"):
        desk.act(desk.invoice(desk.account(plan))["id"], "issue")
    desk.later(25)
    assert desk.chase()["sent"] == 2


def test_drafts_are_never_chased(desk):
    desk.invoice(desk.account("team"))
    desk.act(desk.invoice(desk.account("metered"))["id"], "issue")
    desk.later(30)
    assert desk.chase() == {"sent": 1, "failed": 0}
