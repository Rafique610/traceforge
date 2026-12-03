"""The reported symptom."""

def test_usage_for_an_unknown_customer_is_refused(desk):
    assert desk.use(4040, 7).status_code == 404
