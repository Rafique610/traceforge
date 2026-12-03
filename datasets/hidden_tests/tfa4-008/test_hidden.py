"""Further behaviour the contract promises."""

def test_the_second_customer_is_told_the_event_was_taken(desk):
    first, second = desk.account(), desk.account("team")
    desk.use(first, 7, meter="seats")
    assert desk.use(second, 7, meter="seats").json()["accepted"] is True


def test_a_true_repeat_is_ignored_while_another_customer_counts(desk):
    first, second = desk.account(), desk.account()
    desk.use(first, 3400)
    desk.use(first, 3400)
    desk.use(second, 3400)
    assert desk.line(desk.invoice(second), "api_calls")["qty"] == 3400
