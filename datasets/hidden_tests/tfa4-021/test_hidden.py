"""Further behaviour the contract promises."""

def _late(desk, *plans):
    for plan in plans:
        desk.act(desk.invoice(desk.account(plan))["id"], "issue")
    desk.later(24)


def test_a_long_outage_is_reported_not_raised(desk):
    _late(desk, "team")
    desk.relay_failures = 5
    assert desk.http.post("/dunning/run").json() == {"sent": 0, "failed": 1}


def test_two_invoices_survive_two_failed_sends(desk):
    _late(desk, "team", "metered")
    desk.relay_failures = 2
    assert desk.chase()["sent"] == 2
