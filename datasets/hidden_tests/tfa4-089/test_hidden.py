"""Further behaviour the contract promises."""

def test_an_issued_invoice_is_due_in_two_weeks(desk):
    inv = desk.invoice(desk.account("team"))
    assert desk.act(inv["id"], "issue")["due_on"] == "2026-12-16"
