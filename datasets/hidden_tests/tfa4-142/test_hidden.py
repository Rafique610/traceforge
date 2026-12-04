"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_a_deployed_reminder_goes_out_three_weeks_after_issue(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(20)
    assert desk.chase()["sent"] == 1
