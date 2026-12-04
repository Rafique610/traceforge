"""Further behaviour the contract promises."""


def test_ninety_gigabytes_of_team_storage_cost_nine(desk):
    who = desk.account("team")
    desk.use(who, 90, meter="storage_gb")
    assert desk.invoice(who)["lines"][-1]["amt"] == "9.00"
