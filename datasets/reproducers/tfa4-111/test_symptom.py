"""The reported symptom."""

def test_a_signup_works_with_the_usual_variables(desk):
    assert desk.http.post("/accounts", json={"name": "Acme", "plan": "starter"}).status_code == 201
