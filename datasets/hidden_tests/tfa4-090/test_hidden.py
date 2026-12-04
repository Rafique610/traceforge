"""Further behaviour the contract promises."""

def test_two_relay_failures_are_retried_through(desk):
    desk.relay_failures = 2
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(25)
    assert desk.chase() == {"sent": 1, "failed": 0}


def test_the_relay_receives_the_reminder(desk):
    inv = desk.act(desk.invoice(desk.account("metered"))["id"], "issue")
    desk.later(30)
    desk.chase()
    assert desk.mail == [inv["id"]]
