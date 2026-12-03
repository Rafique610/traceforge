"""The reported symptom."""

def test_credit_larger_than_the_bill_leaves_a_zero_total(desk):
    who = desk.account(credit="30.00")
    assert desk.invoice(who)["total"] == "0.00"
