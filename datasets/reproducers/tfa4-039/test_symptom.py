"""The reported symptom."""

import sys
from types import SimpleNamespace

import worker.main


class Idle(Exception):
    pass


class Strict:
    def __init__(self, *args, socket_timeout=None, **kwargs):
        self.socket_timeout, self.polls = socket_timeout, 0

    def ping(self):
        return True

    def set(self, *args, **kwargs):
        pass

    def brpop(self, key, timeout=0):
        if self.socket_timeout is not None and self.socket_timeout <= timeout:
            raise TimeoutError("Timeout reading from socket")
        self.polls += 1
        if self.polls == 3:
            raise Idle
        return None


def test_an_idle_queue_does_not_crash_the_worker(rig, monkeypatch):
    monkeypatch.setitem(sys.modules, "redis", SimpleNamespace(Redis=Strict))
    try:
        worker.main.main()
    except Idle:
        pass
