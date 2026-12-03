"""The reported symptom."""

def test_november_transfer_is_billed_on_its_own(desk):
    who = desk.account("metered")
    desk.use(who, 30, meter="egress_gb", at="2026-10-20T08:00:00+00:00")
    desk.use(who, 80, meter="egress_gb")
    assert desk.line(desk.invoice(who), "egress_gb")["amt"] == "6.60"
