"""Further behaviour the contract promises."""

import pytest
from worker.retry import with_backoff


def test_the_last_error_reaches_the_caller():
    def boom():
        raise OSError("still down")

    with pytest.raises(OSError):
        with_backoff(boom, retries=2, base=0, sleep=lambda s: None)


def test_a_late_success_is_returned():
    calls = []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise OSError("not yet")
        return "done"

    assert with_backoff(flaky, retries=3, base=0, sleep=lambda s: None) == "done"
