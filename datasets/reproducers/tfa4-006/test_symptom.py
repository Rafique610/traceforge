"""The reported symptom."""

from worker import queue as jobs
from worker.settings import WorkerSettings


def test_pauses_double_from_the_configured_base(rig):
    waits = []
    rig.send(5, "1.00")

    def unreachable(job):
        raise ConnectionError("database went away")

    cfg = WorkerSettings(backoff_base_s=0.5)
    jobs.consume_once(rig.broker, cfg, unreachable, sleep=waits.append)
    assert waits == [0.5, 1.0, 2.0]
