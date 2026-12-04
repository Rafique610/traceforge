"""The reported symptom."""

def test_eighty_gigabytes_of_transfer(desk):
    who = desk.account("metered")
    desk.use(who, 80, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "6.60"
