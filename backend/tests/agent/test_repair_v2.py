# ruff: noqa: E501, E702
"""RC2 repair improvements (agent/repair_v2.py): offline, no network, no model."""

import subprocess
from pathlib import Path
from types import SimpleNamespace as N

import pytest

from traceforge.agent import permissions
from traceforge.agent import repair_v2 as rv
from traceforge.agent.gateway import ModelResponse, ToolCall
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem
from traceforge.repair import policy
from traceforge.repair import scope as frozen

SVC = "lab/billing"
TOML = 'tax_rate = "0.20"\nunits = 5\n'
SETTINGS = "class S:\n    tax_rate: str = '0.10'\n    other: int = 3\n"
FLAT = "def total(s, x):\n    return x * s.tax_rate\n"


def ev(i, kind, content, path=None):
    return EvidenceItem(
        id=f"EV-{i:04d}", kind=kind, service="billing", content=content, sha256="0" * 64, path=path
    )


class Ctx:
    def __init__(self, files):
        self.files = files

    def source_files(self, case):
        return list(self.files)

    def read_file(self, case, path):
        return self.files.get(path)

    def read_symbol(self, case, path, qual):
        return None if qual == "" else self.files.get(path)


def tc(files=None, items=()):
    files = files or {
        f"{SVC}/defaults.toml": TOML,
        f"{SVC}/settings.py": SETTINGS,
        f"{SVC}/flat.py": FLAT,
    }
    return N(
        case=N(service="billing", case_id="c"),
        ctx=Ctx(files),
        v5=True,
        evidence=EvidenceBundle(
            incident_id="i", base_sha="a" * 40, compose_sha256="0" * 64, items=list(items)
        ),
        allowed_path=lambda p: p.startswith(SVC + "/"),
    )


@pytest.fixture(autouse=True)
def fresh(monkeypatch):
    rv.begin()
    monkeypatch.delenv("TRACEFORGE_PERMISSIONS", raising=False)


# ---- 2. validator ------------------------------------------------------------------------------


def frozen_validate(tc_, diag):
    return "unsupported_target: symbol not found"


def test_path_plus_key_without_symbol_is_validated_against_the_key_in_the_file():
    d = N(
        cause_class="configuration",
        path=f"{SVC}/defaults.toml",
        config_key="billing.BILLING_TAX_RATE",
        qualname=None,
    )
    assert rv.wrap_validate_target(frozen_validate)(tc(), d) is None
    assert rv.events()[0]["kind"] == "config_target_validated"


def test_key_absent_from_the_named_file_keeps_the_frozen_abstention():
    d = N(
        cause_class="configuration",
        path=f"{SVC}/defaults.toml",
        config_key="billing.BILLING_NOPE",
        qualname=None,
    )
    assert (
        rv.wrap_validate_target(frozen_validate)(tc(), d) == "unsupported_target: symbol not found"
    )


def test_disallowed_path_and_code_diagnoses_are_untouched():
    d = N(
        cause_class="configuration",
        path="lab/other/x.toml",
        config_key="billing.TAX_RATE",
        qualname=None,
    )
    assert "not permitted" in rv.wrap_validate_target(frozen_validate)(tc(), d)
    d2 = N(cause_class="application_code", path=f"{SVC}/flat.py", config_key=None, qualname="total")
    assert (
        rv.wrap_validate_target(frozen_validate)(tc(), d2) == "unsupported_target: symbol not found"
    )


# ---- 4. D31 ------------------------------------------------------------------------------------

BASE_SRC = (
    'def status(o):\n    if o.state == "shipped":\n        return 200\n    return "pending"\n'
)
TEST_SRC = 'def test_a():\n    assert status(o) == "cancelled"\n    assert total(2) == 4242\n    assert code == 200\n'


def patch_check(new_src, base=BASE_SRC, vocab_srcs=(BASE_SRC, 'X = "cancelled"\nS = 404\n')):
    rv.state().vocab = rv.vocabulary(list(vocab_srcs))
    chk = rv.wrap_check_patch(policy.check_patch)
    return chk("+x\n", {"a.py": base}, {"a.py": new_src}, [TEST_SRC])


def test_domain_vocabulary_literal_is_not_a_copied_test_value():
    r = patch_check(
        'def status(o):\n    if o.state == "cancelled":\n        return 200\n    return "pending"\n'
    )
    assert r.ok and any(e["kind"] == "domain_literal_allowed" for e in rv.events())


def test_a_copied_numeric_test_value_is_still_rejected():
    r = patch_check("def status(o):\n    return 4242\n")
    assert not r.ok and r.reasons == ["test_literal:a.py"]


def test_an_unknown_string_from_the_tests_is_still_rejected():
    r = patch_check('def status(o):\n    return "cancelled"\n', vocab_srcs=("X = 1\n",))
    assert not r.ok


def test_policy_without_vocabulary_is_the_frozen_policy():
    rv.state().vocab = None
    chk = rv.wrap_check_patch(policy.check_patch)
    r = chk(
        "+x\n", {"a.py": BASE_SRC}, {"a.py": 'def status(o):\n    return "cancelled"\n'}, [TEST_SRC]
    )
    assert not r.ok


# ---- 5. imports --------------------------------------------------------------------------------

OLD_MOD = "from decimal import ROUND_HALF_EVEN, Decimal\n\n\ndef rnd(x):\n    return Decimal(x).quantize(Decimal('1'), rounding=ROUND_HALF_EVEN)\n"
NEW_MOD = "from decimal import ROUND_HALF_UP, Decimal\n\n\ndef rnd(x):\n    return Decimal(x).quantize(Decimal('1'), rounding=ROUND_HALF_UP)\n"


def test_changed_import_used_by_the_diagnosed_symbol_is_in_scope():
    diag = N(config_key=None, path="m.py", qualname="rnd")
    chk = rv.wrap_scope_factory(frozen.make_scope_check)(diag)
    assert frozen.make_scope_check(diag)({"m.py": OLD_MOD}, {"m.py": NEW_MOD})  # frozen: rejected
    assert chk({"m.py": OLD_MOD}, {"m.py": NEW_MOD}) == []


def test_changed_import_the_symbol_does_not_use_stays_rejected():
    diag = N(config_key=None, path="m.py", qualname="rnd")
    new = NEW_MOD.replace("ROUND_HALF_UP, Decimal", "ROUND_UP, Decimal").replace(
        "rounding=ROUND_HALF_UP", "rounding=ROUND_HALF_EVEN"
    )
    chk = rv.wrap_scope_factory(frozen.make_scope_check)(diag)
    assert chk({"m.py": OLD_MOD}, {"m.py": new})


def test_non_import_edits_outside_the_symbol_stay_rejected():
    src = "A = 1\n\n\ndef rnd(x):\n    return x\n"
    diag = N(config_key=None, path="m.py", qualname="rnd")
    chk = rv.wrap_scope_factory(frozen.make_scope_check)(diag)
    assert chk({"m.py": src}, {"m.py": src.replace("A = 1", "A = 2")})


# ---- 6. diagnose retry -------------------------------------------------------------------------


def resp(content="x", calls=(), reason="stop"):
    return ModelResponse(
        content=content,
        tool_calls=list(calls),
        provider="p",
        model="m",
        finish_reason=reason,
        tokens_in=5,
        tokens_out=7,
    )


class DR:
    def __init__(self, reason, submitted=None):
        self.submitted, self.failure_reason = submitted, reason
        self.tool_calls = self.invalid_tool_calls = self.rejected = 0
        self.trace = [
            {"tool": "submit_diagnosis", "ok": False, "rejected": True, "error": "bad schema"}
        ]


def test_one_corrective_retry_with_validator_message_and_larger_cap():
    seen = []

    def inner(tc_, ctx, chat, usage, budget, pipeline):
        chat([{"role": "system", "content": "s"}, {"role": "user", "content": "u"}], [{"t": 1}])
        seen.append(len(seen))
        return DR("invalid_output") if len(seen) == 1 else DR(None, submitted=object())

    calls = []

    def chat_fn(messages, tools=None, **kw):
        calls.append((messages, kw))
        return resp()

    out = rv.wrap_diagnose(inner)(tc(), None, chat_fn, N(), 1000, "v5")
    assert out.submitted is not None and len(seen) == 2
    assert "[retry-note]" in calls[1][0][1]["content"] and "bad schema" in calls[1][0][1]["content"]
    assert calls[1][1]["max_tokens"] == rv.DIAG_RETRY_TOKENS and "max_tokens" not in calls[0][1]
    assert [e["kind"] for e in rv.events()] == ["diagnose_retry", "diagnose_retry_result"]


def test_no_second_retry_and_no_retry_for_abstention_or_v4():
    n = []

    def inner(*a):
        n.append(1)
        return DR("model_output_malformed")

    chat_fn = lambda m, t=None, **k: resp()  # noqa: E731
    d = rv.wrap_diagnose(inner)
    assert (
        d(tc(), None, chat_fn, N(), 1, "v5").submitted is None and len(n) == 2
    )  # first run + one retry
    d(tc(), None, chat_fn, N(), 1, "v5")
    assert len(n) == 3  # the per-case retry is spent: only the first run happens
    rv.begin()
    n.clear()
    rv.wrap_diagnose(lambda *a: DR("insufficient_evidence"))(tc(), None, chat_fn, N(), 1, "v5")
    rv.wrap_diagnose(inner)(tc(), None, chat_fn, N(), 1, "v4")
    assert len(n) == 1


# ---- 1. persistence ----------------------------------------------------------------------------


def test_every_request_is_kept_with_messages_and_raw_reply():
    chat = rv.recorded(
        lambda m, t=None, **k: resp(
            "raw reply", [ToolCall(name="submit_diagnosis", arguments="{}")]
        ),
        "diagnose",
    )
    m1 = [{"role": "user", "content": "a"}]
    chat(m1, [{"t": 1}])
    chat([*m1, {"role": "assistant", "content": "b"}], [{"t": 1}])
    p = rv.records()
    assert (
        p[0]["messages"] == m1
        and p[0]["reply"] == "raw reply"
        and p[0]["tool_calls"][0]["name"] == "submit_diagnosis"
    )
    assert "messages" not in p[1] and p[1]["messages_added"] == [
        {"role": "assistant", "content": "b"}
    ]


def test_a_failed_request_is_recorded_with_its_error():
    def boom(*a, **k):
        raise RuntimeError("down")

    with pytest.raises(RuntimeError):
        rv.recorded(boom, "patch")([{"role": "user", "content": "a"}])
    assert rv.records()[0]["error"].startswith("RuntimeError")


# ---- 3 + 7 + 8 + 9. the patch prompt -----------------------------------------------------------

DIAG = N(
    cause_class="configuration",
    config_key="billing.BILLING_TAX_RATE",
    path=f"{SVC}/defaults.toml",
    qualname=None,
    target="billing.BILLING_TAX_RATE",
    rationale="r",
    supporting_evidence_ids=[],
)


def test_first_prompt_is_the_plain_one_and_states_that_earlier_edits_are_never_kept():
    m = rv.build_messages(tc(), DIAG, None)
    s, u = m[0]["content"], m[1]["content"]
    assert "was applied and did not pass" not in s and "ORIGINAL files" in s
    assert "<plan>" not in s and "Reply with SEARCH/REPLACE blocks and nothing else" in s
    assert "<previous_attempts>" not in u


def test_retry_prompt_lists_every_attempt_asks_for_a_plan_and_is_truthful():
    st = rv.state()
    st.history = [
        {"n": 1, "kind": "tested_failed"},
        {"n": 2, "kind": "rejected", "why": "SEARCH text was not found"},
    ]
    m = rv.build_messages(tc(), DIAG, "FAILED test_x expected 3 got 2")
    s, u = m[0]["content"], m[1]["content"]
    assert "<plan>" in s and "value_source" in s
    assert (
        "none of the edits below was kept" in u
        and "Attempt 1" in u
        and "SEARCH text was not found" in u
    )
    assert "FAILED test_x expected 3 got 2" in u


def test_identical_request_is_never_sent_twice():
    sent = []
    rv.state().history = [{"n": 1, "kind": "tested_failed"}]

    def chat(messages, tools=None, **kw):
        sent.append(messages[1]["content"])
        return resp("<<<<<<< SEARCH a\nx\n=======\ny\n>>>>>>> REPLACE")

    ask = rv.wrap_ask_patch(lambda *a: None)
    usage = N(add=lambda r: None)
    ask(tc(), DIAG, chat, usage, "fb", 1)
    ask(tc(), DIAG, chat, usage, "fb", 2)
    assert sent[0] != sent[1] and "DIFFERENT edit" in sent[1]
    assert any(e["kind"] == "identical_prompt_avoided" for e in rv.events())


def test_truncated_patch_reply_gets_one_larger_retry_then_raises():
    from traceforge.agent.gateway import OutputTruncated

    caps = []

    def chat(messages, tools=None, **kw):
        caps.append(kw["max_tokens"])
        return resp("", reason="length")

    with pytest.raises(OutputTruncated):
        rv.wrap_ask_patch(lambda *a: None)(tc(), DIAG, chat, N(add=lambda r: None), None, 0)
    assert caps == [8192, rv.RETRY_TOKENS]
    ok = []

    def chat2(messages, tools=None, **kw):
        ok.append(kw["max_tokens"])
        return (
            resp("", reason="length")
            if len(ok) == 1
            else resp("<<<<<<< SEARCH a\nx\n=======\ny\n>>>>>>> REPLACE")
        )

    rv.begin()
    assert rv.wrap_ask_patch(lambda *a: None)(
        tc(), DIAG, chat2, N(add=lambda r: None), None, 0
    ).startswith("<<<<")


def test_config_origin_block_lists_every_layer_and_reader():
    t = tc(
        items=[
            ev(1, "config", "BILLING_TAX_RATE=0.2  # value in compose", "lab/billing/compose.env")
        ]
    )
    b = rv.origin_block(t, DIAG)
    assert (
        "defaults.toml:1" in b
        and "TOML defaults" in b
        and "settings.py:2" in b
        and "flat.py:2" in b
        and "[reader]" in b
    )
    assert "EV-0001" in b


def test_origin_block_is_empty_for_a_code_diagnosis():
    assert rv.origin_block(tc(), N(config_key=None, path="x.py", qualname="f")) == ""


def test_secondary_candidate_needs_permissions_and_an_editable_non_test_file(monkeypatch):
    fb = "FAILED tests/test_a.py::t - TypeError\nlab/billing/flat.py:2: TypeError\ntests/test_a.py:9: in test"
    diag = N(**{**DIAG.__dict__, "path": f"{SVC}/settings.py"})
    assert rv.secondary_candidate(tc(), diag, fb) is None  # permissions off: not offered
    monkeypatch.setenv("TRACEFORGE_PERMISSIONS", "policy:approve_safe")
    assert rv.secondary_candidate(tc(), diag, fb) == (f"{SVC}/flat.py", 2)
    assert rv.secondary_candidate(tc(), N(path=f"{SVC}/flat.py"), fb) is None  # same as the target
    rv.state().history = [{"n": 1, "kind": "tested_failed"}]
    m = rv.build_messages(tc(), diag, fb)
    assert (
        "<secondary_candidate>" in m[1]["content"]
        and "flat.py" in m[1]["content"]
        and "approval" in m[1]["content"]
    )
    assert permissions.mode() == "policy:approve_safe"


def test_plan_is_parsed_and_unknown_value_source_is_flagged():
    raw = "<plan>\nroot_cause: wrong rate\ntargets: a.py::f\nchange: set 10\nvalue_source: NONE\nexpected: t passes\n</plan>\n<<<<<<< SEARCH a\nx\n=======\ny\n>>>>>>> REPLACE"
    p = rv.parse_plan(raw)
    assert p["change"] == "set 10" and rv._value_unknown(p)
    assert not rv._value_unknown(rv.parse_plan("<plan>\nvalue_source: settings.py:12\n</plan>"))
    assert rv.parse_plan("no plan here") is None


# ---- the attempt loop (history classification), with a real git repo ---------------------------

FILE = "lab/billing/app.py"
SRC = "def rate():\n    return 0.2\n\n\ndef total(x):\n    return x * rate()\n"


@pytest.fixture
def repo(tmp_path: Path):
    r = tmp_path / "r"
    (r / "lab/billing").mkdir(parents=True)
    (r / FILE).write_text(SRC)
    g = lambda *a: subprocess.run(["git", *a], cwd=r, check=True, capture_output=True, text=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "t@t")
    g("config", "user.name", "t")
    g("add", "-A")
    g("commit", "-qm", "b")  # noqa: E702
    return str(r), g("rev-parse", "HEAD").stdout.strip()


def test_run_repair_wrapper_records_rejected_and_tested_attempts(repo):
    good = f"<<<<<<< SEARCH {FILE}\n    return 0.2\n=======\n    return 0.25\n>>>>>>> REPLACE\n"
    bad = f"<<<<<<< SEARCH {FILE}\n    return 9.9\n=======\n    return 1\n>>>>>>> REPLACE\n"
    replies = iter([bad, good, ""])
    seen = []

    def inner(*, propose_edit, **kw):
        for _ in range(3):
            propose_edit(None, "visible fb")
        return "done"

    def fake_propose(c, fb):
        seen.append(list(rv.state().history))
        return next(replies)

    out = rv.wrap_run_repair(inner)(
        propose_edit=fake_propose,
        repo_path=repo[0],
        base_sha=repo[1],
        allowlist=[FILE],
        visible_test_sources=[],
        scope_check=None,
    )
    assert out == "done"
    assert (
        seen[0] == []
        and seen[1][0]["kind"] == "rejected"
        and "not found verbatim" in seen[1][0]["why"]
    )
    assert [h["kind"] for h in seen[2]] == [
        "rejected",
        "tested_failed",
    ]  # a clean edit means it reached the tests
    assert rv.state().vocab is not None


def test_flag_off_installs_nothing(monkeypatch):
    from traceforge.agent import handoff

    monkeypatch.delenv(rv.FLAG, raising=False)
    before = handoff.validate_target
    rv.apply()
    assert handoff.validate_target is before and not rv.enabled()


def test_the_rc1_fingerprint_does_not_cover_this_module():
    from traceforge.evaluation.fingerprint import FILES

    assert "agent/repair_v2.py" not in FILES and rv.fingerprint()["sha256"]
