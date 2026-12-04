"""The reported symptom."""

def test_a_healthy_order_gets_confirmed(rig):
    rig.order(24)
    rig.send(24, "2.40")
    rig.run()
    assert rig.status(24) == "confirmed"
