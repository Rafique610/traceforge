"""The reported symptom."""

def test_a_queued_confirmation_is_picked_up(rig):
    rig.order(15)
    rig.send(15, "1.50")
    rig.run()
    assert rig.status(15) == "confirmed"
