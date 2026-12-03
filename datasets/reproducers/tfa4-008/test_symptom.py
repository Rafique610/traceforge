"""The reported symptom."""

def test_each_customer_is_billed_for_its_own_calls(desk):
    first, second = desk.account(), desk.account()
    desk.use(first, 1200)
    desk.use(second, 1200)
    assert desk.line(desk.invoice(second), "api_calls")["qty"] == 1200
