"""The reported symptom."""

import pytest


def test_the_worker_gives_up_when_the_broker_never_answers(rig, monkeypatch):
    def ping():
        raise ConnectionError("Connection refused")

    monkeypatch.setattr(rig.broker, "ping", ping)
    with pytest.raises(ConnectionError):
        rig.run()
