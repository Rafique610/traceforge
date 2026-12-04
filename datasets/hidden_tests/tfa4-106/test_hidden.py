"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_a_deployed_team_seat_month_totals(desk):
    desk.configure(deployed_environment())
    who = desk.account("team")
    desk.use(who, 1, meter="seats")
    assert desk.invoice(who)["total"] == "73.20"
