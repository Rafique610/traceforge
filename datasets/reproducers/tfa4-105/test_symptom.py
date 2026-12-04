"""The reported symptom."""

def test_forty_gigabytes_of_transfer(desk):
    who = desk.account("metered")
    desk.use(who, 40, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "3.60"
