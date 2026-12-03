"""Further behaviour the contract promises."""

def test_the_deployment_can_change_the_currency(desk):
    desk.configure({"BILLING_CURRENCY": "CHF"})
    assert desk.invoice(desk.account())["currency"] == "CHF"


def test_the_deployment_can_change_the_payment_term(desk):
    desk.configure({"BILLING_NET_DAYS": "21"})
    inv = desk.invoice(desk.account())
    assert desk.act(inv["id"], "issue")["due_on"] == "2026-12-23"
