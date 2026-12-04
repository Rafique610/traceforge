"""The reported symptom."""

import worker.main


def _engine_args(rig, monkeypatch):
    seen = {}

    def build(url, **kw):
        seen.update(kw, url=url)
        return rig.engine

    monkeypatch.setattr(worker.main, "create_engine", build)
    rig.run()
    return seen


def test_the_worker_keeps_a_small_connection_pool(rig, monkeypatch):
    assert _engine_args(rig, monkeypatch)["pool_size"] == 2
