"""Further behaviour the contract promises."""

from conftest import deployed_environment


def test_deployed_and_shipped_invoices_agree_on_the_unit(desk):
    shipped = desk.invoice(desk.account("team"))
    desk.configure(deployed_environment())
    deployed = desk.invoice(desk.account("metered"))
    assert {v for v in deployed.values() if isinstance(v, str) and v.isalpha() and len(v) == 3} == {"EUR"} == {
        v for v in shipped.values() if isinstance(v, str) and v.isalpha() and len(v) == 3}
