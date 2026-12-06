# ruff: noqa: E501, E702
"""Attempt recovery (agent/attempt_recovery.py): truncation retry and rejection feedback."""

import subprocess
from pathlib import Path

import pytest

from traceforge.agent import attempt_recovery as ar
from traceforge.agent.gateway import OutputTruncated

FILE = "lab/svc/app.py"
SRC = "def rate():\n    return 0.2\n\n\ndef total(x):\n    return x * rate()\n\n\ndef again(x):\n    return x * rate()\n"


@pytest.fixture
def repo(tmp_path: Path):
    r = tmp_path / "r"
    (r / "lab/svc").mkdir(parents=True)
    (r / FILE).write_text(SRC)
    g = lambda *a: subprocess.run(["git", *a], cwd=r, check=True, capture_output=True, text=True)  # noqa: E731
    g("init", "-q")
    g("config", "user.email", "t@t")
    g("config", "user.name", "t")
    g("add", "-A")
    g("commit", "-qm", "base")
    return str(r), g("rev-parse", "HEAD").stdout.strip()


def fb(raw, repo, scope=None):
    path, sha = repo
    return ar.rejection_feedback(
        raw,
        repo_path=path,
        base_sha=sha,
        allowlist=[FILE],
        visible_test_sources=[],
        scope_check=scope,
    )


def block(old, new, path=FILE):
    return f"<<<<<<< SEARCH {path}\n{old}\n=======\n{new}\n>>>>>>> REPLACE\n"


def test_no_match_shows_nearest_real_lines(repo):
    out = fb(block("def rate():\n    return 0.20", "def rate():\n    return 0.25"), repo)
    assert "not found verbatim" in out and "1: def rate():" in out and "2:     return 0.2" in out


def test_ambiguous_match_says_how_many_places(repo):
    out = fb(block("* rate()", "* 2"), repo)
    assert "matches 2 places" in out


def test_clean_edit_gives_no_feedback(repo):
    assert fb(block("    return 0.2\n", "    return 0.25\n"), repo) is None


def test_malformed_reply_and_disallowed_path(repo):
    assert "no valid SEARCH/REPLACE" in fb("here is a fix", repo)
    assert "rejected before testing" in fb(block("a", "b", "lab/svc/other.py"), repo)


def test_scope_reason_is_reported(repo):
    out = fb(
        block("    return 0.2\n", "    return 0.25\n"),
        repo,
        scope=lambda o, n: ["edit_outside_diagnosed_target:lab/svc/app.py:2"],
    )
    assert "rejected before testing" in out and "lab/svc/app.py" in out


def test_wrapper_feeds_reason_to_next_attempt_only_without_visible_feedback(repo):
    path, sha = repo
    seen = []
    replies = iter(
        [block("return 0.20", "return 0.3"), block("    return 0.2\n", "    return 0.3\n")]
    )

    def inner(*, propose_edit, **kw):
        seen.append(propose_edit(None, None))
        seen.append(propose_edit(None, None))  # previous reply was rejected: no visible output
        seen.append(propose_edit(None, "visible output"))  # real feedback is never replaced
        return "done"

    got = []

    def propose(c, feedback):
        got.append(feedback)
        return next(replies, block("    return 0.2\n", "    return 0.3\n"))

    run = ar.wrap_run_repair(inner)
    ar.begin()
    assert (
        run(
            propose_edit=propose,
            repo_path=path,
            base_sha=sha,
            allowlist=[FILE],
            visible_test_sources=[],
            scope_check=None,
        )
        == "done"
    )
    assert got[0] is None and "not found verbatim" in got[1] and got[2] == "visible output"
    assert [e["kind"] for e in ar.events()] == ["rejection_feedback"]


def test_truncation_retries_once_with_a_note_and_restores_the_cap():
    from traceforge.agent import patch as patch_mod

    calls = []

    def inner(tc, diag, chat, usage, feedback, k=0):
        calls.append((feedback, k, patch_mod.PATCH_MAX_OUTPUT_TOKENS))
        if len(calls) == 1:
            raise OutputTruncated("cap")
        return "reply"

    ar.begin()
    assert ar.wrap_ask_patch(inner)(None, None, None, None, None, 0) == "reply"
    assert (
        calls[0] == (None, 0, 8192)
        and calls[1][0] == ar.TRUNC_NOTE
        and calls[1][2] == ar.RETRY_TOKENS
    )
    assert patch_mod.PATCH_MAX_OUTPUT_TOKENS == 8192
    assert [e["kind"] for e in ar.events()] == ["truncation_retry"]


def test_a_second_truncation_propagates():
    def inner(*a, **k):
        raise OutputTruncated("cap")

    with pytest.raises(OutputTruncated):
        ar.wrap_ask_patch(inner)(None, None, None, None, None, 0)


def test_off_by_default(monkeypatch):
    monkeypatch.delenv(ar.FLAG, raising=False)
    from traceforge.agent import repair_run

    before = (repair_run.ask_patch, repair_run.run_repair)
    ar.apply()
    assert (repair_run.ask_patch, repair_run.run_repair) == before
