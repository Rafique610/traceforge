"""The reported symptom."""

def test_a_signup_still_works(desk):
    answer = desk.http.post("/accounts", json={"name": "Umbrella", "plan": "metered"})
    assert answer.status_code == 201
