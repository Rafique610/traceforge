"""The reported behaviour, checked."""


def test_a_resent_event_is_counted_once(desk):
    who = desk.account("metered")
    desk.use(who, 500)
    desk.use(who, 500)
    assert desk.line(desk.invoice(who), "api_calls")["qty"] == 500
