"""The reported symptom."""

def test_a_starter_signup_is_accepted(desk):
    assert desk.http.post("/accounts", json={"name": "Acme", "plan": "starter"}).status_code == 201
