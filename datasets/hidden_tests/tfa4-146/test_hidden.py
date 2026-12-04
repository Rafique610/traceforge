"""Further behaviour the contract promises."""


def test_a_metered_invoice_is_chased_once_grace_has_passed(desk):
    desk.act(desk.invoice(desk.account("metered"))["id"], "issue")
    desk.later(18)
    assert desk.chase() == {"sent": 1, "failed": 0}
