"""Further behaviour the contract promises."""

def _again(desk, who, month):
    return desk.http.post(f"/accounts/{who}/invoices", json={"period": month}).status_code


def test_a_paid_month_is_not_billed_again(desk):
    who = desk.account("team")
    inv = desk.invoice(who, "2026-10")
    desk.act(inv["id"], "issue")
    desk.act(inv["id"], "pay")
    assert _again(desk, who, "2026-10") == 409


def test_an_open_december_draft_blocks_another(desk):
    who = desk.account("metered")
    desk.invoice(who, "2026-12")
    assert _again(desk, who, "2026-12") == 409
