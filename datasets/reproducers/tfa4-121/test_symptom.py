"""The reported symptom."""

import pytest


def test_a_dropped_broker_connection_stops_the_worker(rig, monkeypatch):
    def brpop(key, timeout=0):
        raise ConnectionError("Connection reset by peer")

    monkeypatch.setattr(rig.broker, "brpop", brpop)
    with pytest.raises(ConnectionError):
        rig.run()
