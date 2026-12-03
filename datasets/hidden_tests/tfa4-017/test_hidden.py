"""Further behaviour the contract promises."""

import worker.main


def _retries(rig, caplog, monkeypatch, env, oid, amount):
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    worker.main.get_settings.cache_clear()
    rig.send(oid, amount)
    rig.run()
    return len([r for r in caplog.records if "; retrying in" in r.getMessage()])


def test_one_retry_when_configured(rig, caplog, monkeypatch):
    assert _retries(rig, caplog, monkeypatch, {"MAX_RETRIES": "1"}, 70, "6.60") == 1


def test_job_retries_ignore_the_connect_setting(rig, caplog, monkeypatch):
    env = {"MAX_RETRIES": "5", "CONNECT_ATTEMPTS": "2"}
    assert _retries(rig, caplog, monkeypatch, env, 71, "1.10") == 5
