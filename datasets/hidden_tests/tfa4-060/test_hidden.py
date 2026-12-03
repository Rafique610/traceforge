"""Further behaviour the contract promises."""

def test_starter_usage_is_taxed_at_a_fifth(desk):
    who = desk.account()
    desk.use(who, 3000)
    assert desk.invoice(who)["tax"] == "1.80"


def test_a_small_prepaid_balance_is_still_used(desk):
    assert desk.invoice(desk.account(credit="3.00"))["credit"] == "3.00"
