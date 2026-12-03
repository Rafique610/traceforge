"""The reported symptom."""

def test_a_quiet_starter_month_carries_a_fifth_in_tax(desk):
    assert desk.invoice(desk.account())["tax"] == "1.00"
