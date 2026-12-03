"""Further behaviour the contract promises."""

import sys
from types import SimpleNamespace

from worker.queue import BRPOP_TIMEOUT_S, make_client
from worker.settings import WorkerSettings


class Recorder:
    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs


def test_the_read_timeout_outlasts_the_blocking_wait(rig, monkeypatch):
    monkeypatch.setitem(sys.modules, "redis", SimpleNamespace(Redis=Recorder))
    client = make_client(WorkerSettings())
    assert client.kwargs["socket_timeout"] > BRPOP_TIMEOUT_S


def test_responses_are_still_decoded(rig, monkeypatch):
    monkeypatch.setitem(sys.modules, "redis", SimpleNamespace(Redis=Recorder))
    kwargs = make_client(WorkerSettings()).kwargs
    assert kwargs["decode_responses"] is True and kwargs["socket_timeout"] >= 10
