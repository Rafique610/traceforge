"""Further behaviour the contract promises."""

def test_the_whole_allowance_is_free(desk):
    who = desk.account()
    desk.use(who, 1000)
    assert desk.invoice(who)["subtotal"] == "5.00"


def test_only_the_excess_is_charged(desk):
    who = desk.account()
    desk.use(who, 3000)
    assert desk.invoice(who)["total"] == "10.80"
