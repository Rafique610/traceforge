"""The reported symptom."""

from conftest import deployed_environment


def test_the_deployed_service_accepts_a_signup(desk):
    desk.configure(deployed_environment())
    assert desk.http.post("/accounts", json={"name": "Acme", "plan": "starter"}).status_code == 201
