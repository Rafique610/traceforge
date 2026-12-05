"""Multi-account BeatAPI worker pool: per-account pacing/locks, key selection by label, opt-in
Retry-After retries, sanitized errors, atomic cache writes. No network: fake clients only."""

import json
from types import SimpleNamespace

import pytest
from pydantic import SecretStr, ValidationError
from test_beatapi import FakeClient, settings

from traceforge.agent import beatapi, cache
from traceforge.agent.gateway import GatewayError, beatapi_key, chat, make_client
from traceforge.config import Settings

KEY2 = "sk-test-account-two-secret"


@pytest.fixture(autouse=True)
def _iso(monkeypatch, tmp_path):
    monkeypatch.setattr(beatapi, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(beatapi, "STATE_FILE", tmp_path / "state_w1.json")
    monkeypatch.setattr(beatapi, "RUN_LOCK_FILE", tmp_path / "run_w1.lock")
    monkeypatch.setattr(beatapi, "ROOT", tmp_path)  # worker_2+ state lands under tmp/.cache
    beatapi.reset_halt()
    yield
    beatapi.reset_halt()


class FlakyClient(FakeClient):
    """Fails the first `n_fail` requests with `status` (and optional Retry-After), then succeeds."""

    def __init__(self, status: int, n_fail: int, retry_after: str | None = None):
        super().__init__()
        self.status, self.n_fail, self.retry_after = status, n_fail, retry_after

    def _create(self, **kw):
        if len(self.calls) < self.n_fail:
            self.calls.append(kw)
            e = RuntimeError("boom")
            e.status_code = self.status
            headers = {"retry-after": self.retry_after} if self.retry_after else {}
            e.response = SimpleNamespace(headers=headers)
            raise e
        return super()._create(**kw)


# --- per-account isolation ----------
def test_worker_1_keeps_original_paths_and_others_are_separate(tmp_path):
    assert beatapi.state_file("worker_1") == beatapi.STATE_FILE
    assert beatapi.run_lock_file("worker_1") == beatapi.RUN_LOCK_FILE
    paths = {beatapi.state_file(a) for a in beatapi.ACCOUNTS}
    locks = {beatapi.run_lock_file(a) for a in beatapi.ACCOUNTS}
    assert len(paths) == len(locks) == 6


def test_unknown_account_label_is_refused():
    with pytest.raises(beatapi.BeatApiRefused):
        beatapi.state_file("worker_9")
    with pytest.raises(ValidationError):
        Settings(beatapi_account="worker_9")


def test_accounts_pace_independently_and_each_keeps_its_own_interval(tmp_path):
    a, b = beatapi.state_file("worker_1"), beatapi.state_file("worker_2")
    t = {"now": 1000.0}
    beatapi.pace(sleep=lambda s: None, now=lambda: t["now"], state_file=a, interval=62)
    beatapi.stamp_done(now=lambda: t["now"], state_file=a)
    assert beatapi.seconds_until_allowed(1000.0, a, 62) == pytest.approx(62.0)
    assert beatapi.seconds_until_allowed(1000.0, b, 62) == 0.0  # worker_2 is not slowed by worker_1


def test_interval_can_never_go_below_60_seconds(tmp_path):
    with pytest.raises(ValidationError):
        Settings(beatapi_min_interval_s=30)
    a = beatapi.state_file("worker_1")
    beatapi.pace(sleep=lambda s: None, now=lambda: 0.0, state_file=a)
    beatapi.stamp_done(now=lambda: 0.0, state_file=a)
    assert beatapi.seconds_until_allowed(0.0, a, interval=10) == pytest.approx(60.0)
    assert beatapi.MIN_INTERVAL_S == 90.0  # the default is unchanged


def test_retry_after_block_is_honoured_by_pacing(tmp_path):
    a = beatapi.state_file("worker_3")
    beatapi.block_until(5000.0, state_file=a)
    assert beatapi.seconds_until_allowed(4900.0, a, 60) == pytest.approx(100.0)


# --- keys by label ----------
def test_each_account_uses_its_own_key(tmp_path):
    s1 = settings(tmp_path)
    s2 = settings(tmp_path, beatapi_account="worker_2", beatapi_api_key_2=SecretStr(KEY2))
    assert beatapi_key(s1) == "sk-test-secret-value"
    assert beatapi_key(s2) == KEY2


def test_account_without_key_is_refused_by_label_only(tmp_path):
    s = settings(tmp_path, beatapi_account="worker_4", beatapi_api_key_4=SecretStr(""))  # not .env
    with pytest.raises(GatewayError) as e:
        make_client(s)
    assert "worker_4" in str(e.value) and "sk-" not in str(e.value)


# --- retries (opt-in) ----------
def test_default_still_halts_on_the_first_429(tmp_path, monkeypatch):
    monkeypatch.setattr(beatapi.time, "sleep", lambda s: None)
    client = FlakyClient(429, n_fail=1, retry_after="5")
    with pytest.raises(GatewayError, match="429"):
        chat([{"role": "user", "content": "x"}], settings=settings(tmp_path), client=client)
    assert len(client.calls) == 1 and beatapi.halted()


def test_429_waits_retry_after_then_resends_the_same_request(tmp_path, monkeypatch):
    sleeps: list[float] = []
    monkeypatch.setattr(beatapi.time, "sleep", lambda s: sleeps.append(s))
    client = FlakyClient(429, n_fail=1, retry_after="45")
    s = settings(tmp_path, beatapi_max_retries=3, beatapi_account="worker_2",
                 beatapi_api_key_2=SecretStr(KEY2))  # fmt: skip
    r = chat([{"role": "user", "content": "x"}], settings=s, client=client, use_cache=False)
    assert r.content == "ok" and not beatapi.halted()
    assert len(client.calls) == 2 and client.calls[0] == client.calls[1]  # identical bytes resent
    assert any(w >= 45 for w in sleeps)  # Retry-After honoured before the resend
    row = json.loads((tmp_path / "ledger.jsonl").read_text().splitlines()[-1])
    assert row["account"] == "worker_2"
    log = (tmp_path / "calls.jsonl").read_text()
    assert KEY2 not in log and '"account": "worker_2"' in log and '"retry": 1' in log


def test_retries_run_out_then_halt_with_a_sanitized_error(tmp_path, monkeypatch):
    monkeypatch.setattr(beatapi.time, "sleep", lambda s: None)
    client = FlakyClient(503, n_fail=10)
    s = settings(tmp_path, beatapi_max_retries=2)
    with pytest.raises(GatewayError) as e:
        chat([{"role": "user", "content": "x"}], settings=s, client=client, use_cache=False)
    assert len(client.calls) == 3 and beatapi.halted()
    assert "sk-" not in str(e.value) and "503" in str(e.value)


def test_non_retryable_status_is_never_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(beatapi.time, "sleep", lambda s: None)
    client = FlakyClient(401, n_fail=10)
    with pytest.raises(GatewayError, match="401"):
        chat([{"role": "user", "content": "x"}], settings=settings(tmp_path, beatapi_max_retries=5),
             client=client, use_cache=False)  # fmt: skip
    assert len(client.calls) == 1


def test_retry_after_reader_ignores_garbage_and_caps_large_values():
    def exc(h=None, body=None):
        e = RuntimeError("x")
        e.response = SimpleNamespace(headers=h or {})
        e.body = body
        return e

    assert beatapi.retry_after_s(exc({"retry-after": "abc"})) is None
    assert beatapi.retry_after_s(exc(body={"retry_after_seconds": 12})) == 12.0
    assert beatapi.retry_after_s(exc({"retry-after": "99999"})) == 900.0


# --- shared cache between workers ----------
def test_cache_put_is_atomic_and_leaves_no_temp_files(tmp_path):
    cache.put(tmp_path, "beatapi", "m", "ab" * 32, {"q": 1}, {"content": "a"})
    cache.put(tmp_path, "beatapi", "m", "ab" * 32, {"q": 1}, {"content": "a"})
    assert cache.get(tmp_path, "beatapi", "m", "ab" * 32) == {"content": "a"}
    assert not list(tmp_path.rglob("*.tmp"))


def test_second_feedback_arm_reuses_the_identical_first_request(tmp_path, monkeypatch):
    """Attempt-1 sharing: the condition is not in the cache key, so an identical request from the
    other feedback arm (any worker, same cache dir) is a cache hit and is not sent again."""
    monkeypatch.setattr(beatapi.time, "sleep", lambda s: None)
    msgs = [{"role": "user", "content": "diagnose case X"}]
    c1, c2 = FakeClient(), FakeClient()
    s_w1 = settings(tmp_path)
    s_w2 = settings(tmp_path, beatapi_account="worker_2", beatapi_api_key_2=SecretStr(KEY2))
    first = chat(msgs, settings=s_w1, client=c1)  # F0 on worker_1
    again = chat(msgs, settings=s_w2, client=c2)  # F1 on worker_2, same bytes
    later = chat(msgs, settings=s_w2, client=c2, attempt_index=2)  # attempt 2 is never shared
    assert len(c1.calls) == 1 and again.cache_hit and len(c2.calls) == 1
    assert first.content == again.content and not later.cache_hit
