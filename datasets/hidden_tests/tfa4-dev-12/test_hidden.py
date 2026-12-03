"""Further behaviour the contract promises."""

from conftest import deployed_environment


def _issue(desk):
    desk.configure(deployed_environment())
    desk.act(desk.invoice(desk.account())["id"], "issue")


def test_nothing_before_the_agreed_day(desk):
    _issue(desk)
    desk.later(19)
    assert desk.chase()["sent"] == 0


def test_chased_on_the_agreed_day(desk):
    _issue(desk)
    desk.later(20)
    assert desk.chase() == {"sent": 1, "failed": 0}
