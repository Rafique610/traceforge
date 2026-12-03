"""The reported symptom."""

def test_a_draft_can_still_be_built(desk):
    who = desk.account()
    desk.use(who, 10)
    assert desk.invoice(who)["status"] == "draft"
