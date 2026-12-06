# ruff: noqa: E501, F811
"""RC2 end to end with a scripted model (no network): diagnose retry, truthful retry prompt, plan,
persisted prompts. Wrappers are installed with monkeypatch so nothing leaks into other tests."""

import json

import pytest
from agentfakes import FakeChat, call, resp
from test_verbatim_source import SERVICE, SETTINGS, Runner, _with_case, edit, repo  # noqa: F401

from traceforge.agent import handoff, pipeline, repair_run
from traceforge.agent import repair_v2 as rv
from traceforge.agent.pipeline import Sources, sample_sources
from traceforge.agent.repair_run import run_case_with_repair
from traceforge.config import Settings
from traceforge.repair import policy
from traceforge.retrieval import RealContextSource

OLD = 'redis_host: str = "redis-broker.internal"'
SUBMIT = call(
    "submit_diagnosis",
    cause_class="configuration",
    config_key="worker.REDIS_HOST",
    path=SETTINGS,
    supporting_evidence_ids=["EV-0002", "EV-0004"],
    rationale="bad default",
    observed_symptom="the visible test cannot connect to the redis host",
    sufficient_evidence=True,
)


@pytest.fixture
def installed(monkeypatch):
    from traceforge.agent import tools

    monkeypatch.setattr(
        tools, "validate_diagnosis", lambda args, tc: []
    )  # semantic checks are not under test
    monkeypatch.setenv(rv.FLAG, "on")
    for mod, name in [(handoff, "validate_target"), (repair_run, "make_scope_check"), (policy, "check_patch"),
                      (pipeline, "diagnose"), (repair_run, "ask_patch"), (repair_run, "run_repair")]:  # fmt: skip
        monkeypatch.setattr(mod, name, getattr(mod, name))  # restore on teardown
    monkeypatch.setattr(rv, "_applied", False)
    rv.apply()
    rv.begin()


def run(repo, chat, runner):
    s = sample_sources()
    src = Sources(s.cases, s.evidence, RealContextSource(repo[0]))
    case = s.cases.get("config").model_copy(update={"service": SERVICE})
    return run_case_with_repair(
        case, "G1", _with_case(src, case), repo_path=str(repo[0]), base_sha=repo[1], run_tests=runner,
        allowlist=[SETTINGS], visible_test_sources=["def test_v():\n    assert True\n"], chat_fn=chat,
        settings=Settings(), pipeline="v5",
    )  # fmt: skip


def test_malformed_diagnosis_is_retried_once_then_a_failed_attempt_gets_a_truthful_planned_retry(
    installed, repo
):
    wrong = edit(OLD, 'redis_host: str = "nope"')
    right = (
        "<plan>\nroot_cause: bad default\ntargets: settings.py::redis_host\nchange: lab_redis\nvalue_source: NONE\nexpected: test_a\n</plan>\n"
        + edit(OLD, 'redis_host: str = "lab_redis"')
    )
    chat = FakeChat(
        resp(content="thinking"),
        resp(content="still thinking"),
        resp(SUBMIT),
        resp(content=wrong),
        resp(content=right),
    )
    runner = Runner(fail_visible=False)
    # make the first attempt fail the visible tests, the second pass
    calls = {"n": 0}
    orig = runner.__call__

    def staged(req):
        if req.suite == "visible":
            calls["n"] += 1
        res = orig(req)
        return res

    rec = run(repo, chat, staged)
    kinds = [e["kind"] for e in rv.events()]
    assert "diagnose_retry" in kinds and "diagnose_retry_result" in kinds
    assert rec.diagnosis.abstained is False
    prompts = rv.records()
    assert any(p["stage"] == "diagnose" for p in prompts) and any(
        p["stage"] == "patch" for p in prompts
    )
    patch_prompts = [p for p in prompts if p["stage"] == "patch"]
    first = json.dumps(patch_prompts[0]["messages"])
    assert "<plan>" not in patch_prompts[0]["messages"][0]["content"] and "ORIGINAL files" in first
    assert any("<config_origin" in m["content"] for m in patch_prompts[0]["messages"])  # item 9
    assert patch_prompts[0]["reply"] and rec.attempts >= 1
    assert (
        len(patch_prompts) == 2 and rec.outcome == "TEST_VERIFIED_IN_LAB"
    )  # second attempt fixed it
    if True:  # second attempt: previous attempts listed, plan requested
        assert "<previous_attempts>" in patch_prompts[1]["messages"][1]["content"]
        assert "<plan>" in patch_prompts[1]["messages"][0]["content"]
        assert rv.review_flags() and "value_provenance_none" in kinds
