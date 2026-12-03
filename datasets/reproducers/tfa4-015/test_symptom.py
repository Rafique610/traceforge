"""The reported symptom."""

def test_every_report_in_the_month_is_counted(desk):
    who = desk.account()
    for day in ("03", "10", "17"):
        desk.use(who, 600, at=f"2026-11-{day}T08:00:00+00:00")
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 1800
