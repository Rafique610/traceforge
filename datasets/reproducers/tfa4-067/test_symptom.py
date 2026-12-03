"""The reported symptom."""

from conftest import deployed_environment


def test_a_deployed_starter_invoice_is_exact_to_the_cent(desk):
    desk.configure(deployed_environment())
    who = desk.account()
    desk.use(who, 1234)
    assert desk.invoice(who)["total"] == "6.56"
