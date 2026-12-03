"""The reported symptom."""

def test_a_signup_with_a_debt_as_prepaid_balance_is_refused(desk):
    body = {"name": "Acme", "plan": "starter", "credit": "-25.00"}
    assert desk.http.post("/accounts", json=body).status_code == 422
