"""Further behaviour the contract promises."""

def test_new_year_midnight_is_january_only(desk):
    who = desk.account()
    desk.use(who, 900, at="2027-01-01T00:00:00+00:00")
    assert desk.line(desk.invoice(who, "2026-12"), "api_calls")["qty"] == 0
    assert desk.line(desk.invoice(who, "2027-01"), "api_calls")["qty"] == 900


def test_seats_at_the_start_of_november_skip_october(desk):
    who = desk.account("team")
    desk.use(who, 3, meter="seats", at="2026-11-01T00:00:00+00:00")
    assert desk.line(desk.invoice(who, "2026-10"), "seats")["qty"] == 0
