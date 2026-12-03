"""The reported symptom."""

def test_a_queued_order_gets_confirmed(rig):
    rig.order(12)
    rig.send(12, "9.90")
    rig.run()
    assert rig.status(12) == "confirmed"
