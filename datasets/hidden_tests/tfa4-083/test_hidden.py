"""Further behaviour the contract promises."""

import worker.main


def _engine_args(rig, monkeypatch):
    seen = {}

    def build(url, **kw):
        seen.update(kw, url=url)
        return rig.engine

    monkeypatch.setattr(worker.main, "create_engine", build)
    rig.run()
    return seen


def test_the_pool_stays_within_the_database_share(rig, monkeypatch):
    assert _engine_args(rig, monkeypatch)["pool_size"] in range(1, 6)
