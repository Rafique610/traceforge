"""Further behaviour the contract promises."""

import sys
from types import SimpleNamespace

import worker.main


def test_the_standard_broker_port_is_announced(rig, caplog):
    rig.run()
    assert "on localhost:6379" in caplog.text


def test_the_broker_host_is_not_the_database_host(rig, monkeypatch):
    monkeypatch.setenv("REDIS_HOST", "queue.internal")
    monkeypatch.setenv("DB_HOST", "store.internal")
    worker.main.get_settings.cache_clear()
    hosts = []
    monkeypatch.setitem(sys.modules, "redis",
                        SimpleNamespace(Redis=lambda **kw: hosts.append(kw["host"]) or rig.broker))
    rig.run()
    assert hosts == ["queue.internal"]
