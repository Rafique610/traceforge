"""Further behaviour the contract promises."""

def test_early_morning_usage_east_counts_in_the_earlier_month(desk):
    who = desk.account()
    desk.use(who, 2000, at="2026-12-01T03:00:00+05:00")
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 2000


def test_new_year_eve_usage_west_moves_to_january(desk):
    who = desk.account()
    desk.use(who, 700, at="2026-12-31T22:15:00-03:00")
    assert desk.line(desk.invoice(who, "2027-01"), "api_calls")["qty"] == 700
