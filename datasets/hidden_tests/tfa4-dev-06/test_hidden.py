"""Further behaviour the contract promises."""

def test_the_second_storage_boundary(desk):
    who = desk.account("team")
    desk.use(who, 500, meter="storage_gb")
    assert desk.line(desk.invoice(who), "storage_gb")["amt"] == "40.00"


def test_the_call_boundary_of_the_metered_plan(desk):
    who = desk.account("metered")
    desk.use(who, 5000)
    assert desk.line(desk.invoice(who), "api_calls")["amt"] == "15.00"
