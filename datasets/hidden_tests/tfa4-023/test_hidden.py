"""Further behaviour the contract promises."""

def test_issuing_sets_a_due_date(desk):
    who = desk.account("metered")
    assert desk.act(desk.invoice(who)["id"], "issue")["due_on"] is not None


def test_cancelling_an_issued_invoice_returns_its_credit(desk):
    who = desk.account(credit="2.50")
    inv = desk.invoice(who)["id"]
    desk.act(inv, "issue")
    desk.act(inv, "cancel")
    assert desk.invoice(who, "2026-11")["credit"] == "2.50"
