"""The reported symptom."""


def test_fifty_gigabytes_of_team_storage_cost_five(desk):
    who = desk.account("team")
    desk.use(who, 50, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "5.00"
