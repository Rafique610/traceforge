"""The reported symptom."""

import worker.main


def test_the_worker_opens_the_configured_database(rig, monkeypatch):
    seen, engine = [], rig.engine
    monkeypatch.setenv("DB_NAME", "orders_live")
    worker.main.get_settings.cache_clear()
    monkeypatch.setattr(worker.main, "create_engine", lambda url, **k: seen.append(url) or engine)
    rig.run()
    assert seen[0].database == "orders_live"
