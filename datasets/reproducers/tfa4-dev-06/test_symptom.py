"""The reported symptom."""

def test_a_quantity_on_the_boundary_keeps_the_lower_band_rate(desk):
    who = desk.account("team")
    desk.use(who, 100, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "10.00"
