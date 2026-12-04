"""Further behaviour the contract promises."""

def test_a_payment_term_from_the_environment_is_used(desk):
    desk.configure({"BILLING_NET_DAYS": "7"})
    inv = desk.invoice(desk.account("team"))
    assert desk.act(inv["id"], "issue")["due_on"] == "2026-12-09"
