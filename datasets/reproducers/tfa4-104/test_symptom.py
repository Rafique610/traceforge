"""The reported symptom."""

def test_a_team_signup_is_accepted(desk):
    assert desk.http.post("/accounts", json={"name": "Acme", "plan": "team"}).status_code == 201
