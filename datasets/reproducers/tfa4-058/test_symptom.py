"""The reported symptom."""

def test_the_worker_waits_out_a_slow_broker_start(rig):
    left = [4]

    def ping():
        if left[0]:
            left[0] -= 1
            raise ConnectionError("broker still starting")
        return True

    rig.monkeypatch.setattr(rig.broker, "ping", ping)
    rig.order(61)
    rig.send(61, "6.10")
    rig.run()
    assert rig.status(61) == "confirmed"
