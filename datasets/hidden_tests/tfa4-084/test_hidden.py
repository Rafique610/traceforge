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


def test_the_address_ends_with_the_shop_database(rig, monkeypatch):
    url = _engine_args(rig, monkeypatch)["url"]
    assert url.render_as_string(hide_password=True).rsplit("/", 1)[1] == "shop"
