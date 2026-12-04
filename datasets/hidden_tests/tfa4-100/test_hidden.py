"""Further behaviour the contract promises."""

def test_sixty_gigabytes_at_the_entry_rate(desk):
    who = desk.account("team")
    desk.use(who, 60, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "6.00"


def test_eighty_gigabytes_at_the_entry_rate(desk):
    who = desk.account("team")
    desk.use(who, 80, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "8.00"
