"""The reported symptom."""

def test_a_confirmation_is_still_processed(rig):
    rig.order(28)
    rig.send(28, "2.80")
    rig.run()
    assert rig.status(28) == "confirmed"
