"""The reported symptom."""

def test_three_hundred_gigabytes_get_the_middle_rate(desk):
    who = desk.account("team")
    desk.use(who, 300, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "24.00"
