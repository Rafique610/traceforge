"""The reported symptom."""

def test_a_quiet_starter_month_carries_tax(desk):
    assert desk.invoice(desk.account())["tax"] != "0.00"
