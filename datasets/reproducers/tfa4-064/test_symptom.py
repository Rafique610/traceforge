"""The reported symptom."""

from conftest import deployed_environment


def test_a_reminder_outlives_one_relay_failure_as_deployed(desk):
    desk.configure(deployed_environment())
    desk.relay_failures = 1
    desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(35)
    assert desk.chase()["sent"] == 1
