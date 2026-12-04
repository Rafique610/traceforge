"""Further behaviour the contract promises."""

def test_the_storage_line_carries_the_reported_amount(desk):
    who = desk.account("team")
    desk.use(who, 120, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "9.60"
