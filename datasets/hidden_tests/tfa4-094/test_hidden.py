"""Further behaviour the contract promises."""

def test_the_calls_line_uses_the_reported_meter(desk):
    who = desk.account()
    desk.use(who, 5000)
    assert [x["label"] for x in desk.invoice(who)["lines"]] == ["base fee", "api_calls"]


def test_five_thousand_calls_total(desk):
    who = desk.account()
    desk.use(who, 5000)
    assert desk.invoice(who)["total"] == "15.60"
