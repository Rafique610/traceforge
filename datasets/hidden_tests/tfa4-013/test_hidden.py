"""Further behaviour the contract promises."""

def test_issuing_sets_the_due_date_from_the_shipped_term(desk):
    who = desk.account("team")
    assert desk.act(desk.invoice(who)["id"], "issue")["due_on"] == "2026-12-16"


def test_a_configured_term_of_a_week(desk):
    desk.configure({"BILLING_NET_DAYS": "7"})
    who = desk.account("metered")
    assert desk.act(desk.invoice(who)["id"], "issue")["due_on"] == "2026-12-09"
