"""The reported symptom."""


def test_two_hundred_gigabytes_of_transfer_cost_fifteen(desk):
    who = desk.account("metered")
    desk.use(who, 200, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "15.00"
