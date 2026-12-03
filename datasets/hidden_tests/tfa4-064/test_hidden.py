"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_two_relay_failures_are_absorbed_as_deployed(desk):
    desk.configure(deployed_environment())
    desk.relay_failures = 2
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(30)
    assert desk.chase() == {"sent": 1, "failed": 0}


def test_a_single_try_still_sends_when_the_relay_is_fine(desk):
    desk.configure({"BILLING_REMINDER_ATTEMPTS": "1"})
    inv = desk.act(desk.invoice(desk.account("metered"))["id"], "issue")
    desk.later(40)
    desk.chase()
    assert desk.mail == [inv["id"]]
