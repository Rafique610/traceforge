# ruff: noqa: E501
"""Bounded recovery for patch attempts that fail before any test runs (opt-in, OUTSIDE the RC1 set).

Measured gap (TF-A4 test, saved records, 6 Dec 2026): in the best condition 23 of 40 unverified
ordinary cases ended in an attempt-level rejection, not in a wrong fix:
  - `output_truncated` (9): the model spent the whole 8,192-token output budget thinking. An empty
    reply ends the case at once as NO_PATCH (repair/loop.py), so no second try was ever made.
  - `no_match` / `ambiguous_match` (4), `test_literal` (6), `edit_outside_diagnosed_target` (4):
    the attempt was rejected before testing, and the next attempt received NO feedback (only
    visible-test output is fed back, and a rejected edit has none): `feedback_received` is null in
    all three attempts of tfa4-096.

Two wrappers, both around module globals of agent/repair_run.py (the fingerprinted files are not
edited; the default path is unchanged):

1. `ask_patch`: when the reply was truncated with no content, ask ONCE more with a note to answer
   with the edit blocks only and a larger output budget. One extra request at most per attempt.
2. `run_repair`: wraps `propose_edit`. If the previous reply was rejected by the deterministic
   checks, the same checks are re-derived from the repository (never from test output) and the
   reason is given to the next attempt: the nearest real lines for a SEARCH text that does not
   match, how many places an ambiguous one matches, and the policy or scope reason otherwise.
   Visible-test feedback, when there is some, is left untouched. Nothing here reads hidden tests
   or gold labels, and no limit changes (3 attempts, 2 files, 60 lines, no test edits).

Enable with TRACEFORGE_ATTEMPT_RECOVERY=on (batch flag --attempt-recovery).
"""

from __future__ import annotations

import contextvars
import difflib
import os
import threading
from typing import Any

FLAG = "TRACEFORGE_ATTEMPT_RECOVERY"
RETRY_TOKENS = 12288  # one retry after truncation; the normal cap is 8,192
MAX_FEEDBACK = 1800
_applied = False
_log: contextvars.ContextVar[list | None] = contextvars.ContextVar(
    "attempt_recovery_log", default=None
)
_cap_lock = threading.Lock()

TRUNC_NOTE = (
    "Your previous reply used the whole output budget before it contained any edit. Do not "
    "deliberate at length: answer now with only the SEARCH/REPLACE block(s) for the diagnosed "
    "target, copying SEARCH text exactly from <source_file>."
)


def enabled() -> bool:
    return os.environ.get(FLAG, "").strip().lower() in ("1", "on", "true", "yes")


def begin() -> None:
    _log.set([])


def events() -> list:
    return list(_log.get() or [])


def _note(kind: str, **kw: Any) -> None:
    log = _log.get()
    if log is not None:
        log.append({"kind": kind, **kw})


# ---- 1. truncation -------------------------------------------------------------------------


def wrap_ask_patch(inner):
    from traceforge.agent import patch as patch_mod
    from traceforge.agent.gateway import OutputTruncated

    def ask(tc, diag, chat_fn, usage, feedback, attempt_index=0):
        try:
            return inner(tc, diag, chat_fn, usage, feedback, attempt_index)
        except OutputTruncated:
            _note("truncation_retry", attempt=attempt_index)
            note = TRUNC_NOTE if not feedback else f"{feedback}\n\n{TRUNC_NOTE}"
            with _cap_lock:  # the cap is a module constant read by ask_patch
                old, patch_mod.PATCH_MAX_OUTPUT_TOKENS = (
                    patch_mod.PATCH_MAX_OUTPUT_TOKENS,
                    RETRY_TOKENS,
                )
                try:
                    return inner(tc, diag, chat_fn, usage, note, attempt_index + 50)
                finally:
                    patch_mod.PATCH_MAX_OUTPUT_TOKENS = old

    ask.__wrapped__ = inner  # type: ignore[attr-defined]
    return ask


# ---- 2. rejection feedback -----------------------------------------------------------------


def _closest(text: str, search: str) -> str:
    """The real lines of `text` nearest to the first line of `search` (what the model meant)."""
    lines = text.splitlines()
    first = next((x.strip() for x in search.splitlines() if x.strip()), "")
    if not first or not lines:
        return ""
    stripped = [x.strip() for x in lines]
    best = difflib.get_close_matches(first, stripped, n=1, cutoff=0.6)
    if not best:
        return ""
    i = stripped.index(best[0])
    a, b = max(0, i - 1), min(len(lines), i + max(3, len(search.splitlines())) + 1)
    return "\n".join(f"{n + 1}: {lines[n]}" for n in range(a, b))


def rejection_feedback(raw, *, repo_path, base_sha, allowlist, visible_test_sources, scope_check):
    """Why the deterministic checks reject `raw`, or None if they would not. Mirrors
    repair/loop.py in the same order; reads only the base revision and the visible test text."""
    from traceforge.repair import policy
    from traceforge.repair.edits import EditError, apply_edits, parse_blocks, to_unified_diff
    from traceforge.repair.scope import describe_reasons
    from traceforge.repair.worktree import read_base_file

    try:
        blocks = parse_blocks(raw)
    except EditError as e:
        return f"The reply held no valid SEARCH/REPLACE block ({e.reason})."
    if reasons := policy.check_paths([b.path for b in blocks], list(allowlist)):
        return f"The edit was rejected before testing: {describe_reasons(reasons)}."
    old: dict[str, str] = {}
    for p in dict.fromkeys(b.path for b in blocks):
        text, link = read_base_file(repo_path, base_sha, p)
        if link or text is None:
            return f"The file {p} cannot be edited (missing, binary or a symlink)."
        old[p] = text
    parts = []
    for b in blocks:
        n = old[b.path].count(b.old)
        if n == 0:
            near = _closest(old[b.path], b.old)
            parts.append(
                f"SEARCH text for {b.path} was not found verbatim."
                + (
                    f" The nearest real lines are:\n{near}\nCopy the SEARCH text from the file exactly, including indentation."
                    if near
                    else ""
                )
            )
        elif n > 1:
            parts.append(
                f"SEARCH text for {b.path} matches {n} places; add surrounding lines so it matches exactly once."
            )
    if parts:
        return "The edit was rejected before testing.\n" + "\n".join(parts)
    try:
        new = apply_edits(old, blocks)
    except EditError as e:
        return f"The edit could not be applied ({e.reason})."
    diff = to_unified_diff(old, new)
    if not diff:
        return "The edit changed nothing."
    pol = policy.check_patch(diff, old, new, list(visible_test_sources))
    reasons = list(pol.reasons) if not pol.ok else []
    if not reasons and scope_check is not None:
        reasons = scope_check(old, new)
    if reasons:
        return (
            "The edit was rejected before testing: "
            + describe_reasons(reasons)
            + ". Change only what the diagnosed target needs, and do not copy literal values from the tests."
        )
    return None


def wrap_run_repair(inner):
    def run(*, propose_edit, **kw):
        prev: list[str | None] = [None]
        ctx = {
            k: kw.get(k)
            for k in ("repo_path", "base_sha", "allowlist", "visible_test_sources", "scope_check")
        }
        from traceforge.agent import permissions

        if permissions.mode() != "off":  # a scope check may raise a permission request: never twice
            ctx["scope_check"] = None

        def propose(c, feedback):
            fb = feedback
            if feedback is None and prev[0]:
                try:
                    why = rejection_feedback(
                        prev[0], repo_path=ctx["repo_path"], base_sha=ctx["base_sha"],
                        allowlist=ctx["allowlist"] or [],
                        visible_test_sources=ctx["visible_test_sources"] or [],
                        scope_check=ctx["scope_check"],
                    )  # fmt: skip
                except Exception:  # recovery never breaks a run
                    why = None
                if why:
                    fb = why[:MAX_FEEDBACK]
                    _note("rejection_feedback", text=fb[:300])
            raw = propose_edit(c, fb)
            prev[0] = raw
            return raw

        return inner(propose_edit=propose, **kw)

    run.__wrapped__ = inner  # type: ignore[attr-defined]
    return run


def apply() -> None:
    """Install the wrappers once when the flag is on; otherwise nothing changes."""
    global _applied
    if _applied or not enabled():
        return
    from traceforge.agent import repair_run

    repair_run.ask_patch = wrap_ask_patch(repair_run.ask_patch)
    repair_run.run_repair = wrap_run_repair(repair_run.run_repair)
    _applied = True
