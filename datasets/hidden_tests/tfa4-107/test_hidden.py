"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_no_deployed_reminder_after_ten_days(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(10)
    assert desk.chase() == {"sent": 0, "failed": 0}
