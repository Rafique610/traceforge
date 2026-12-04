"""Further behaviour the contract promises."""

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


def test_the_default_broker_address_is_loopback(rig, monkeypatch):
    seen = _dialled(rig, monkeypatch)
    assert f"{seen['host']}:{seen['port']}" == "localhost:6379"
