"""Further behaviour the contract promises."""

def test_the_last_minute_of_a_later_year_counts(desk):
    who = desk.account()
    desk.use(who, 77, at="2027-12-31T23:59:00+00:00")
    desk.use(who, 88, at="2028-01-01T00:00:00+00:00")
    assert desk.line(desk.invoice(who, "2027-12"), "api_calls")["qty"] == 77
    assert desk.line(desk.invoice(who, "2028-01"), "api_calls")["qty"] == 88
