"""The reported symptom."""

def test_usage_at_midnight_on_the_first_belongs_to_the_new_month_only(desk):
    who = desk.account()
    desk.use(who, 2500, at="2026-12-01T00:00:00+00:00")
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 0
