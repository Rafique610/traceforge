"""The reported symptom."""

def test_late_evening_usage_west_of_greenwich_counts_in_the_next_month(desk):
    who = desk.account()
    desk.use(who, 1500, at="2026-11-30T23:30:00-02:00")
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 0
