"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_the_deployed_service_knows_the_team_plan(desk):
    desk.configure(deployed_environment())
    answer = desk.http.post("/accounts", json={"name": "Globex", "plan": "team"})
    assert answer.status_code == 201


def test_a_call_line_keeps_its_cents(desk):
    who = desk.account()
    desk.use(who, 1777)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "1.55"
