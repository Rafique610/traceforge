"""The reported symptom."""

def test_a_resent_event_is_not_reported_as_new(desk):
    who = desk.account()
    desk.use(who, 450)
    assert desk.use(who, 450).status_code == 200
