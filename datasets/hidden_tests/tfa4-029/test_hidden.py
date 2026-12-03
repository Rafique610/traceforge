"""Further behaviour the contract promises."""

def _open(desk, plan):
    return desk.http.post("/accounts", json={"name": "Initech", "plan": plan}).status_code


def test_plan_names_are_exact(desk):
    assert _open(desk, "Team") == 422


def test_a_blank_plan_is_refused(desk):
    assert _open(desk, "") == 422
