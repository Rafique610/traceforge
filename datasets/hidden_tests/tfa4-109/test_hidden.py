"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_the_deployed_reminder_run_answers(desk):
    desk.configure(deployed_environment())
    assert desk.http.post("/dunning/run").status_code == 200
