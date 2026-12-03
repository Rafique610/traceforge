"""The reported symptom."""

def test_the_liveness_key_is_written(rig):
    rig.order(4)
    rig.send(4, "1.50")
    rig.run()
    assert rig.broker.exists("worker:heartbeat")
