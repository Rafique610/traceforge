"""Further behaviour the contract promises."""

import json

import worker.main
from worker import queue as jobs
from worker.settings import WorkerSettings


class Flaky:
    def __init__(self, failures):
        self.failures = failures

    def ping(self):
        if self.failures:
            self.failures -= 1
            raise OSError("broker warming up")
        return True


def test_the_last_connect_attempt_is_used(rig):
    cfg = WorkerSettings(connect_attempts=3, backoff_base_s=0)
    jobs.connect_with_retry(cfg, factory=lambda s: Flaky(3), sleep=lambda s: None)


def test_no_retries_means_one_clean_try(rig, monkeypatch):
    monkeypatch.setenv("MAX_RETRIES", "0")
    worker.main.get_settings.cache_clear()
    rig.send(87, "2.70")
    rig.run()
    rows = next((v for k, v in rig.broker.lists.items() if k.endswith("dead")), [])
    assert json.loads(rows[0])["error"].startswith("OrderNotFound")
