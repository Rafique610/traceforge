"""The reported symptom."""

import pytest


def test_an_unreachable_broker_stops_the_start_up(rig, monkeypatch):
    def refuse():
        raise ConnectionError("Error 111 connecting to localhost:6379. Connection refused.")

    monkeypatch.setattr(rig.broker, "ping", refuse)
    with pytest.raises(ConnectionError):
        rig.run()
