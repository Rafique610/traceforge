"""The reported symptom."""

import sys
from types import SimpleNamespace


def _dialled(rig, monkeypatch):
    seen = {}

    def dial(**kw):
        seen.update(kw)
        return rig.broker

    monkeypatch.setitem(sys.modules, "redis", SimpleNamespace(Redis=dial))
    rig.run()
    return seen


def test_a_local_worker_dials_the_local_broker(rig, monkeypatch):
    assert _dialled(rig, monkeypatch)["host"] == "localhost"
