"""The reported symptom."""

def test_reported_storage_is_billed(desk):
    who = desk.account("team")
    desk.use(who, 300, meter="storage_gb")
    assert desk.invoice(who)["subtotal"] == "73.00"
