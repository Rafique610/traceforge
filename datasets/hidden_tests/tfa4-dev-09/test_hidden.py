"""Further behaviour the contract promises."""

def test_tax_after_a_larger_credit(desk):
    inv = desk.invoice(desk.account("team", credit="9.00"))
    assert (inv["tax"], inv["total"]) == ("8.00", "48.00")


def test_payment_is_due_after_two_weeks(desk):
    inv = desk.invoice(desk.account())
    assert desk.act(inv["id"], "issue")["due_on"] == "2026-12-16"
