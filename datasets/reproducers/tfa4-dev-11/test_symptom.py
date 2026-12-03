"""The reported symptom."""

def test_a_rate_set_for_the_deployment_is_used(desk):
    desk.configure({"BILLING_TAX_RATE": "0.10"})
    assert desk.invoice(desk.account())["tax"] == "0.50"
