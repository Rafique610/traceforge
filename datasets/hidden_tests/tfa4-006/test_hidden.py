"""Further behaviour the contract promises."""

from worker import queue as jobs
from worker.settings import WorkerSettings


class Flaky:
    def __init__(self, failures):
        self.failures = failures

    def ping(self):
        if self.failures:
            self.failures -= 1
            raise OSError("connection refused")
        return True


def test_broker_reconnect_pauses_double(rig):
    waits = []
    cfg = WorkerSettings(backoff_base_s=2.0, connect_attempts=4)
    jobs.connect_with_retry(cfg, factory=lambda s: Flaky(3), sleep=waits.append)
    assert waits == [2.0, 4.0, 8.0]


def test_job_retries_pause_from_the_first_try(rig):
    waits = []
    rig.send(12, "3.30")

    def broken(job):
        raise TimeoutError("statement timeout")

    cfg = WorkerSettings(backoff_base_s=0.25, max_retries=2)
    jobs.consume_once(rig.broker, cfg, broken, sleep=waits.append)
    assert waits == [0.25, 0.5]
