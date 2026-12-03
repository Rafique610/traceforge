"""Further behaviour the contract promises."""

def test_heavy_metered_use_gets_the_advertised_bulk_rate(desk):
    who = desk.account("metered")
    desk.use(who, 8000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "20.00"


def test_light_team_storage_pays_the_first_band_rate(desk):
    who = desk.account("team")
    desk.use(who, 50, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "5.00"
