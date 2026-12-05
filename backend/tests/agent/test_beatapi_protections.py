"""Pool protections: global pause, 401/402/403 hard stops (no retry, no account switch), safe
error details, scheduler skipping paused / hard-stopped slots. Fake clients only; no network."""

import json
from types import SimpleNamespace

import pytest
from pydantic import SecretStr
from test_beatapi import FakeClient, settings
from test_beatapi_accounts import KEY2, FlakyClient

from traceforge.agent import beatapi
from traceforge.agent.gateway import GatewayError, chat
from traceforge.evaluation import scheduler as sch

MSG = [{"role": "user", "content": "x"}]


@pytest.fixture(autouse=True)
def _iso(monkeypatch, tmp_path):
    monkeypatch.setattr(beatapi, "LEDGER", tmp_path / "ledger.jsonl")
    monkeypatch.setattr(beatapi, "STATE_FILE", tmp_path / "state_w1.json")
    monkeypatch.setattr(beatapi, "RUN_LOCK_FILE", tmp_path / "run_w1.lock")
    monkeypatch.setattr(beatapi, "ROOT", tmp_path)
    monkeypatch.setattr(beatapi, "PAUSE_FILE", tmp_path / ".cache" / "beatapi_PAUSE")
    monkeypatch.setattr(beatapi.time, "sleep", lambda s: None)
    beatapi.reset_halt()
    yield
    beatapi.reset_halt()


def test_pause_blocks_every_request_before_sending(tmp_path):
    beatapi.pause("owner investigating")
    c = FakeClient()
    with pytest.raises(GatewayError, match="(?i)pause"):
        chat(MSG, settings=settings(tmp_path), client=c, use_cache=False)
    assert c.calls == []
    beatapi.reset_halt()
    beatapi.resume()
    assert chat(MSG, settings=settings(tmp_path), client=c, use_cache=False).content == "ok"


def test_pause_set_during_pacing_wait_stops_the_send(tmp_path, monkeypatch):
    real = beatapi.pace

    def pace_then_pause(*a, **kw):
        r = real(*a, **kw)
        beatapi.pause("set while waiting")
        return r

    monkeypatch.setattr(beatapi, "pace", pace_then_pause)
    c = FakeClient()
    with pytest.raises(GatewayError):
        chat(MSG, settings=settings(tmp_path), client=c, use_cache=False)
    assert c.calls == []


@pytest.mark.parametrize("status", [401, 402, 403])
def test_auth_errors_are_hard_stops_even_with_retries_enabled(tmp_path, status):
    c = FlakyClient(status, n_fail=10)
    s = settings(tmp_path, beatapi_max_retries=5, beatapi_account="worker_2",
                 beatapi_api_key_2=SecretStr(KEY2))  # fmt: skip
    with pytest.raises(GatewayError) as e:
        chat(MSG, settings=s, client=c, use_cache=False)
    assert len(c.calls) == 1 and beatapi.halted() and KEY2 not in str(e.value)
    hs = beatapi.hard_stopped("worker_2")
    assert hs and hs["status"] == status and KEY2 not in json.dumps(hs)
    assert beatapi.hard_stopped("worker_1") is None  # nothing moves to another account
    beatapi.reset_halt()  # a new process still refuses the stopped account
    c2 = FakeClient()
    with pytest.raises(GatewayError):
        chat(MSG, settings=s, client=c2, use_cache=False)
    assert c2.calls == []


def test_error_details_extract_code_message_request_id_only():
    e = RuntimeError("denied")
    e.status_code = 403
    e.body = {"error": {"code": "account_suspended", "type": "permission_error",
                        "message": "m" * 500}}  # fmt: skip
    e.response = SimpleNamespace(headers={"x-request-id": "req_123",
                                          "authorization": "Bearer sk-secret"})  # fmt: skip
    d = beatapi.error_details(e)
    assert d["status"] == 403 and d["code"] == "account_suspended" and d["request_id"] == "req_123"
    assert len(d["message"]) == 300 and "sk-secret" not in json.dumps(d)


def test_transient_errors_still_back_off_and_retry(tmp_path):
    c = FlakyClient(503, n_fail=1)
    r = chat(MSG, settings=settings(tmp_path, beatapi_max_retries=2), client=c, use_cache=False)
    assert r.content == "ok" and len(c.calls) == 2 and beatapi.hard_stopped("worker_1") is None


def test_scheduler_skips_paused_pool_and_hard_stopped_slots(tmp_path):
    s = sch.Scheduler([], tmp_path / "st.json", lambda a, sl: 0, slots=beatapi.ACCOUNTS,
                      pacing_file=lambda sl: tmp_path / f"p_{sl}.json")  # fmt: skip
    assert s._slot_ok("worker_1")
    beatapi.record_hard_stop("worker_3", {"status": 403})
    assert not s._slot_ok("worker_3") and "worker_3" in s.halted and s._slot_ok("worker_1")
    beatapi.pause("x")
    assert not s._slot_ok("worker_1")


def test_call_log_records_effort_and_served_model(tmp_path):
    c = FakeClient()
    chat(MSG, settings=settings(tmp_path), client=c, use_cache=False)
    row = json.loads((tmp_path / "calls.jsonl").read_text().splitlines()[-1])
    assert row["reasoning_effort"] == "low" and "served_model" in row and "finish_reason" in row


# --- single owner-authorized account (after the multi-account ban) ----------
@pytest.fixture
def real_gate(monkeypatch, tmp_path):
    monkeypatch.setattr(beatapi, "AUTH_FILE", tmp_path / ".cache" / "beatapi_AUTHORIZED.json")
    monkeypatch.setattr(beatapi, "is_authorized", lambda a: beatapi.authorized_account() == a)


def _authorize(account, **extra):
    beatapi.AUTH_FILE.parent.mkdir(parents=True, exist_ok=True)
    rec = {"account": account, "authorized_by": "owner", "beatapi_clearance_ref": "ticket-1"}
    rec.update(extra)
    beatapi.AUTH_FILE.write_text(json.dumps(rec), "utf-8")


def test_nothing_is_sent_without_an_owner_authorization(tmp_path, real_gate):
    c = FakeClient()
    with pytest.raises(GatewayError, match="not the owner-authorized"):
        chat(MSG, settings=settings(tmp_path), client=c, use_cache=False)
    assert c.calls == []


def test_incomplete_authorization_record_is_ignored(tmp_path, real_gate):
    _authorize("worker_1", beatapi_clearance_ref="")
    assert beatapi.authorized_account() is None


def test_only_the_authorized_account_sends_and_others_never_do(tmp_path, real_gate):
    _authorize("worker_6")
    s6 = settings(tmp_path, beatapi_account="worker_6", beatapi_api_key_6=SecretStr("sk-test-6"))
    assert chat(MSG, settings=s6, client=FakeClient(), use_cache=False).content == "ok"
    beatapi.reset_halt()
    c1 = FakeClient()
    with pytest.raises(GatewayError, match="not the owner-authorized"):
        chat(MSG, settings=settings(tmp_path), client=c1, use_cache=False)  # worker_1
    assert c1.calls == []


def test_failed_attempts_are_counted_in_the_persistent_ledger(tmp_path, monkeypatch):
    monkeypatch.setattr(beatapi, "ERROR_LEDGER", tmp_path / "errors.jsonl")
    c = FlakyClient(503, n_fail=10)
    with pytest.raises(GatewayError):
        chat(MSG, settings=settings(tmp_path), client=c, use_cache=False)
    errs = tmp_path / "errors.jsonl"
    rows = [json.loads(x) for x in errs.read_text().splitlines()]
    assert rows[-1]["type"] == "error" and rows[-1]["status"] == 503
    assert not (tmp_path / "ledger.jsonl").exists()  # usage ledger stays completed-only
    assert beatapi.requests_today("worker_1", paths=(tmp_path / "ledger.jsonl", errs)) == 1


def test_scheduler_only_uses_the_authorized_account(tmp_path, real_gate):
    s = sch.Scheduler([], tmp_path / "st.json", lambda a, sl: 0, slots=beatapi.ACCOUNTS,
                      pacing_file=lambda sl: tmp_path / f"p_{sl}.json")  # fmt: skip
    assert not any(s._slot_ok(a) for a in beatapi.ACCOUNTS)
    _authorize("worker_1")
    assert [a for a in beatapi.ACCOUNTS if s._slot_ok(a)] == ["worker_1"]
