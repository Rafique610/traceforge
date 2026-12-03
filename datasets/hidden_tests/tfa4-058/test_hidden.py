"""Further behaviour the contract promises."""

import pytest
import worker.main


def _refuse(rig, times):
    left = [times]

    def ping():
        if left[0]:
            left[0] -= 1
            raise ConnectionError("connection refused")
        return True

    rig.monkeypatch.setattr(rig.broker, "ping", ping)


def test_six_refusals_are_still_within_the_default_wait(rig):
    _refuse(rig, 6)
    rig.order(62)
    rig.send(62, "6.20")
    rig.run()
    assert rig.status(62) == "confirmed"


def test_an_explicit_single_retry_is_respected(rig, monkeypatch):
    monkeypatch.setenv("CONNECT_ATTEMPTS", "1")
    worker.main.get_settings.cache_clear()
    _refuse(rig, 2)
    with pytest.raises(ConnectionError):
        rig.run()
