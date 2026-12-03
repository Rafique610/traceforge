"""The reported symptom."""

def test_a_dead_relay_is_reported_as_failure(desk):
    who = desk.account()
    desk.act(desk.invoice(who)["id"], "issue")
    desk.later(30)
    desk.relay_failures = 50
    assert desk.chase() == {"sent": 0, "failed": 1}
