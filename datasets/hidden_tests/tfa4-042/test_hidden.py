"""Further behaviour the contract promises."""

def test_heavy_metered_calls_get_the_lower_rate(desk):
    who = desk.account("metered")
    desk.use(who, 6000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "15.00"


def test_the_top_storage_tier_applies_to_every_gigabyte(desk):
    who = desk.account("team")
    desk.use(who, 600, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "30.00"
