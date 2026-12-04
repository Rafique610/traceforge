"""The reported symptom."""

def test_a_fresh_install_accepts_a_starter_signup(desk):
    assert desk.http.post("/accounts", json={"name": "Acme", "plan": "starter"}).status_code == 201
