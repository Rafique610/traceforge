"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_the_deployed_waiting_period_lasts_to_its_fifth_day(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account("team"))["id"], "issue")
    desk.later(19)
    assert desk.chase() == {"sent": 0, "failed": 0}
