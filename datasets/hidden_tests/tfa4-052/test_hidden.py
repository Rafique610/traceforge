"""Further behaviour the contract promises."""

def test_one_cent_below_zero_is_refused(desk):
    answer = desk.http.post("/accounts", json={"name": "Globex", "plan": "team", "credit": "-0.01"})
    assert answer.status_code == 422


def test_a_refused_signup_leaves_no_account_behind(desk):
    desk.http.post("/accounts", json={"name": "Initech", "plan": "metered", "credit": "-40"})
    assert desk.http.post("/accounts/1/invoices", json={"period": "2026-11"}).status_code == 404
