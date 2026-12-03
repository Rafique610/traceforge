"""The reported symptom."""

import sys
from types import SimpleNamespace

import worker.main


def test_the_worker_dials_the_broker_it_was_given(rig, monkeypatch):
    monkeypatch.setenv("REDIS_HOST", "cache.lab")
    worker.main.get_settings.cache_clear()
    seen = {}

    def dial(**kw):
        seen.update(kw)
        return rig.broker

    monkeypatch.setitem(sys.modules, "redis", SimpleNamespace(Redis=dial))
    rig.run()
    assert (seen["host"], seen["port"]) == ("cache.lab", 6379)
