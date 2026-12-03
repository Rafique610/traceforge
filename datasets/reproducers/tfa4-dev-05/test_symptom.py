"""The reported symptom."""

def test_december_usage_is_billed(desk):
    who = desk.account()
    desk.use(who, 4100, at="2026-12-09T08:30:00+00:00")
    assert desk.line(desk.invoice(who, "2026-12"), "api_calls")["qty"] == 4100
