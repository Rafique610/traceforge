"""The reported symptom."""

def test_tax_is_charged_on_what_remains_after_credit(desk):
    inv = desk.invoice(desk.account(credit="2.00"))
    assert (inv["tax"], inv["total"]) == ("0.60", "3.60")
