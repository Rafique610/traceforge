"""Further behaviour the contract promises."""

def test_the_message_goes_out_once_the_relay_returns(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(40)
    desk.relay_failures = 70
    desk.chase()
    desk.relay_failures = 0
    assert desk.chase() == {"sent": 1, "failed": 0}


def test_every_unsent_invoice_is_counted(desk):
    who = desk.account()
    for month in ("2026-09", "2026-10"):
        desk.act(desk.invoice(who, month)["id"], "issue")
    desk.later(45)
    desk.relay_failures = 99
    assert desk.chase() == {"sent": 0, "failed": 2}
