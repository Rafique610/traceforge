"""The reported symptom."""

from conftest import deployed_environment


def test_a_three_week_old_debt_is_chased_as_deployed(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account())["id"], "issue")
    desk.later(35)
    assert desk.chase()["sent"] == 1
