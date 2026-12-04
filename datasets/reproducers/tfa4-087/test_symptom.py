"""The reported symptom."""

def test_a_quiet_starter_month_is_taxed_one_euro(desk):
    assert desk.invoice(desk.account())["tax"] == "1.00"
