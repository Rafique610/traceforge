"""The reported symptom."""

def test_no_liveness_key_without_a_broker(rig, monkeypatch):
    def ping():
        raise ConnectionError("Connection refused")

    monkeypatch.setattr(rig.broker, "ping", ping)
    try:
        rig.run()
    except ConnectionError:
        pass
    assert not rig.broker.exists("worker:heartbeat")
