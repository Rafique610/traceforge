"""Further behaviour the contract promises."""

def test_seats_from_two_reports_add_up(desk):
    who = desk.account("team")
    desk.use(who, 4, meter="seats", at="2026-11-05T09:30:00+00:00")
    desk.use(who, 2, meter="seats", at="2026-11-20T16:45:00+00:00")
    assert desk.line(desk.invoice(who), "seats")["qty"] == 6


def test_storage_reports_add_up_per_meter(desk):
    who = desk.account("team")
    desk.use(who, 40, meter="storage_gb", at="2026-11-02T01:00:00+00:00")
    desk.use(who, 70, meter="storage_gb", at="2026-11-28T23:00:00+00:00")
    assert desk.line(desk.invoice(who), "storage_gb")["qty"] == 110
