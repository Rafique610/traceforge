"""Further behaviour the contract promises."""

import pytest
from worker import queue as jobs
from worker.settings import WorkerSettings


class Flaky:
    def __init__(self, failures):
        self.failures, self.calls = failures, 0

    def ping(self):
        self.calls += 1
        if self.failures:
            self.failures -= 1
            raise OSError("broker still starting")
        return True


def test_start_up_waits_for_a_slow_broker(rig):
    broker, waits = Flaky(2), []
    cfg = WorkerSettings(connect_attempts=5, backoff_base_s=0.5)
    assert jobs.connect_with_retry(cfg, factory=lambda s: broker, sleep=waits.append) is broker
    assert broker.calls == 3 and waits == [0.5, 1.0]


def test_gives_up_after_the_configured_attempts(rig):
    broker = Flaky(99)
    cfg = WorkerSettings(connect_attempts=3, backoff_base_s=0)
    with pytest.raises(OSError):
        jobs.connect_with_retry(cfg, factory=lambda s: broker, sleep=lambda s: None)
    assert broker.calls == 4
