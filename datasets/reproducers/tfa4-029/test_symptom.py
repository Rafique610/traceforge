"""The reported symptom."""

def test_an_unknown_plan_is_refused_when_the_account_is_opened(desk):
    reply = desk.http.post("/accounts", json={"name": "Globex", "plan": "premium"})
    assert reply.status_code == 422
