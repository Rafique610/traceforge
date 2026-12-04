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


def test_the_worker_opens_the_shop_database(rig, monkeypatch):
    assert _engine_args(rig, monkeypatch)["url"].database == "shop"
