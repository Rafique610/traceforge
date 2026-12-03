"""The reported symptom."""

def test_a_queued_confirmation_confirms_the_order(rig):
    rig.order(31)
    rig.send(31, "5.60")
    rig.run()
    assert rig.status(31) == "confirmed"
