"""The reported symptom."""

from conftest import deployed_environment


def test_no_deployed_reminder_eighteen_days_after_issue(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(18)
    assert desk.chase()["sent"] == 0
