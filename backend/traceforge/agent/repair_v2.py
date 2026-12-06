# ruff: noqa: E501
"""RC2 diagnosis-to-repair improvements (opt-in TRACEFORGE_REPAIR_V2=on; OUTSIDE the RC1 file set).

Why (docs/d4/REPAIR_FORENSICS.md, 6 Dec 2026): 86/106 diagnoses were correct but only 67/106 were
verified. The saved records show deterministic defects between a correct diagnosis and a verified
repair. Nothing in the fingerprinted RC1 files is edited; this module wraps module globals from
outside (the pattern of attempt_recovery.py / multi_target.py), so the default path is unchanged.

Nine changes, each general (derived from the diagnosis, the repository and the test output only; no
case ids, no gold labels, no expected answers):

 1. Persistence: the exact messages and raw reply of every diagnose and patch request, per attempt
    (`prompts.jsonl`), plus the rejection detail and the repair plan (`repair_v2.json`). No extra
    model request.
 2. Config-target validator: a diagnosis that names a path AND a config key (no symbol) is checked
    against the key in that file, not as a code symbol (frozen rule: "symbol not found").
 3. Retry loop: the prompt says the shown files are the ORIGINAL files and that no earlier edit was
    kept; every earlier attempt's outcome (rejection reason or tested failure) is listed; a request
    identical to an earlier one is never sent again.
 4. D31 `test_literal`: a literal that is the service's own domain vocabulary (an identifier-like
    string, or an HTTP status code, already present in the service's base source) is not treated as
    a copied test value. Every other literal stays protected.
 5. Scope: a changed import line is in scope when the diagnosed symbol uses the imported name.
 6. Diagnose: ONE corrective retry after `model_output_malformed` / `invalid_output`, with the
    validator's message and a larger output cap.
 7. Plan-on-failure: after a failed attempt the patch reply starts with a short structured plan
    (root cause, targets, change, value source, expected behaviour). A value whose source is NONE is
    recorded for the engineer's review (never blocks, never auto-approved).
 8. Secondary target: when a failing test's traceback passes through an editable file outside the
    diagnosed target, that file is shown and the model may edit it. This only works through the
    EXISTING permission workflow (agent/permissions.py): the edit is a `file_write` request that the
    engineer (or the declared evaluation policy) must approve. With permissions off it is not offered.
 9. Config origin: for a configuration diagnosis the patch prompt lists every declaration/override of
    the key (TOML defaults, settings defaults) and every reader, from the repository snapshot.

Unchanged: 3 attempts, at most 2 files, 60 changed lines, no test edits, hidden suite once on the
frozen patch, hash-bound approvals, hidden-test isolation (HiddenLeakGuard wraps the chat function
this module receives), control handling.
"""

from __future__ import annotations

import ast
import contextvars
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

FLAG = "TRACEFORGE_REPAIR_V2"
RETRY_TOKENS = 12288  # patch reply truncated with no content: one retry (normal cap 8,192)
DIAG_RETRY_TOKENS = 8192  # diagnose retry (normal cap 4,096)
MAX_HISTORY = 3
_applied = False
PKG = Path(__file__).resolve().parents[1]
FILES = ("agent/repair_v2.py",)  # RC2 fingerprint (RC1 fingerprint is unchanged)

TRUNC_NOTE = (
    "Your previous reply used the whole output budget before it contained any edit. Do not "
    "deliberate at length: answer now with only the SEARCH/REPLACE block(s) for the diagnosed "
    "target, copying SEARCH text exactly from <source_file>."
)
OLD_RULE = re.compile(r"- If <visible_test_feedback> is present.*?\n", re.S)
NEW_RULE = (
    "- Earlier edits are never kept: <source_file> always shows the ORIGINAL files, and every edit "
    "you write must use SEARCH text copied from them. If <previous_attempts> or "
    "<visible_test_feedback> is present, read why the earlier edit failed (the rejection reason, or "
    "expected vs actual in the test output) and write a different edit. Do not repeat a failed edit.\n"
    "- Take the new value of a constant from the code, configuration, evidence or test output shown; "
    "do not guess it.\n"
)
PLAN_FORMAT = (
    "Reply with a short plan, then the SEARCH/REPLACE blocks, and nothing else. The plan has "
    "exactly this form:\n<plan>\nroot_cause: ...\ntargets: path::symbol (at most 2 files)\n"
    "change: ...\nvalue_source: where the new value or logic comes from (file:line, evidence id or "
    "test output), or NONE if nothing shown supports the value (never invent one)\n"
    "expected: the failing assertion this makes pass\n</plan>\n"
    "Then the blocks, in exactly this format:"
)
PLAIN_FORMAT = "Reply with SEARCH/REPLACE blocks and nothing else, in exactly this format:"


def enabled() -> bool:
    return os.environ.get(FLAG, "").strip().lower() in ("1", "on", "true", "yes")


def fingerprint() -> dict:
    from traceforge.evaluation.fingerprint import code_fingerprint

    return code_fingerprint(FILES, PKG)


# ---- per-case state -------------------------------------------------------------------------


class _State:
    def __init__(self) -> None:
        self.events: list[dict] = []
        self.prompts: list[dict] = []
        self.history: list[dict] = []  # one entry per earlier patch attempt of this case
        self.sent: set[str] = set()  # sha256 of every patch request already made
        self.last_msgs: dict[str, list] = {}
        self.vocab: dict[str, set] | None = None
        self.prev_raw: str | None = None
        self.flags: list[dict] = []  # values without a stated source (engineer review)
        self.diag_retried = False


_st: contextvars.ContextVar[_State | None] = contextvars.ContextVar("repair_v2", default=None)


def begin() -> None:
    _st.set(_State())


def state() -> _State:
    s = _st.get()
    if s is None:
        s = _State()
        _st.set(s)
    return s


def events() -> list[dict]:
    return list(state().events)


def records() -> list[dict]:
    return list(state().prompts)


def review_flags() -> list[dict]:
    return list(state().flags)


def _note(kind: str, **kw: Any) -> None:
    state().events.append({"kind": kind, **kw})


# ---- 1. persistence -------------------------------------------------------------------------


def recorded(chat_fn, stage: str):
    """Wrap a chat function so the exact messages and the raw reply are kept (no extra request)."""

    def chat(messages, tools=None, **kw):
        s = state()
        row: dict[str, Any] = {
            "n": len(s.prompts) + 1,
            "stage": stage,
            "attempt_index": kw.get("attempt_index", 0),
            "max_tokens": kw.get("max_tokens"),
            "messages_sha256": hashlib.sha256(
                json.dumps(messages, sort_keys=True).encode()
            ).hexdigest(),
        }
        prev = s.last_msgs.get(stage)
        if stage == "diagnose" and prev and messages[: len(prev)] == prev:
            row["messages_added"] = messages[len(prev) :]  # the first request holds the full prompt
        else:
            row["messages"] = messages
        s.last_msgs[stage] = list(messages)
        s.prompts.append(row)
        try:
            resp = chat_fn(messages, tools, **kw)
        except Exception as e:
            row["error"] = f"{type(e).__name__}: {str(e)[:300]}"
            raise
        row.update(
            reply=resp.content,
            finish_reason=resp.finish_reason,
            tool_calls=[
                {"name": c.name, "arguments": c.arguments} for c in (resp.tool_calls or [])
            ],
            tokens_in=resp.tokens_in,
            tokens_out=resp.tokens_out,
        )
        return resp

    return chat


# ---- 2. config-target validator -------------------------------------------------------------


def wrap_validate_target(inner):
    from traceforge.contracts.case_manifest import REPAIRABLE
    from traceforge.repair.config_scope import aliases

    def validate(tc, diag):
        if (
            diag is not None
            and diag.cause_class in REPAIRABLE
            and diag.path
            and diag.config_key
            and not diag.qualname
        ):
            if not tc.allowed_path(diag.path):
                return "unsupported_target: path not permitted"
            read = getattr(tc.ctx, "read_file", None)
            text = read(tc.case, diag.path) if read else None
            if text is not None and any(
                n in text.lower() for n in aliases(diag.config_key, diag.path)
            ):
                _note("config_target_validated", path=diag.path, key=diag.config_key)
                return None  # a config diagnosis: the key is declared in the named file
        return inner(tc, diag)

    validate.__wrapped__ = inner  # type: ignore[attr-defined]
    return validate


# ---- 4. D31 domain vocabulary ---------------------------------------------------------------

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_\-]{2,}$")


def vocabulary(texts: list[str]) -> dict[str, set]:
    """Literals already present anywhere in the service's own (non-test) base source."""
    strs: set = set()
    ints: set = set()
    for t in texts:
        try:
            tree = ast.parse(t)
        except SyntaxError:
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Constant):
                if isinstance(n.value, str) and _IDENT.match(n.value):
                    strs.add(n.value)
                elif (
                    isinstance(n.value, int)
                    and not isinstance(n.value, bool)
                    and 100 <= n.value <= 599
                ):
                    ints.add(n.value)
    return {"str": strs, "int": ints}


def _domain(lit: tuple, vocab: dict[str, set]) -> bool:
    typ, v = lit
    return (typ == "str" and v in vocab["str"]) or (typ == "int" and v in vocab["int"])


def wrap_check_patch(inner):
    from traceforge.repair import policy

    def check(diff_text, old_files, new_files, visible_test_sources=()):
        res = inner(diff_text, old_files, new_files, visible_test_sources)
        vocab = state().vocab
        if not vocab or not any(r.startswith("test_literal:") for r in res.reasons):
            return res
        test_lits: Any = policy.Counter()
        for src in visible_test_sources:
            try:
                test_lits += policy._literals(ast.parse(src))
            except SyntaxError:
                continue
        keep, freed = [], []
        for r in res.reasons:
            if not r.startswith("test_literal:"):
                keep.append(r)
                continue
            path = r.split(":", 1)[1]
            try:
                added = policy._literals(ast.parse(new_files[path]), True) - policy._literals(
                    ast.parse(old_files[path]), True
                )
            except (KeyError, SyntaxError):
                keep.append(r)
                continue
            bad = [lit for lit in set(added) & set(test_lits) if not _domain(lit, vocab)]
            if bad:
                keep.append(r)
            else:
                freed.append(path)
        if freed:
            _note("domain_literal_allowed", paths=freed)
        res.reasons = keep
        res.ok = not keep
        return res

    check.__wrapped__ = inner  # type: ignore[attr-defined]
    return check


# ---- 5. import-line scope -------------------------------------------------------------------


def _import_names(lines: list[str]) -> set[str] | None:
    names: set[str] = set()
    for ln in lines:
        if not ln.strip():
            continue
        try:
            body = ast.parse(ln.strip()).body
        except SyntaxError:
            return None
        if len(body) != 1 or not isinstance(body[0], ast.Import | ast.ImportFrom):
            return None
        for a in body[0].names:
            names.add((a.asname or a.name).split(".")[0])
    return names


def allowed_import_hunks(old: str, new: str, qual: str) -> set[int]:
    """1-based start lines of changed import lines whose names the diagnosed symbol (in the NEW
    file) uses. A changed import that nothing in the diagnosed symbol uses stays out of scope."""
    from traceforge.repair import scope as frozen

    rng = frozen.symbol_range(new, qual)
    if rng is None:
        return set()
    body = "\n".join(new.splitlines()[rng[0] - 1 : rng[1]])
    ok: set[int] = set()
    for i1, _i2, olds, news in frozen._hunks(old, new):
        if not news:
            continue
        before, after = _import_names(olds), _import_names(news)
        if before is None or after is None:
            continue  # not purely import lines
        if any(re.search(rf"\b{re.escape(n)}\b", body) for n in after - before):  # NEW names only
            ok.add(i1 + 1)
    return ok


def wrap_scope_factory(inner_factory):
    from traceforge.repair import scope as frozen

    def factory(diag):
        base = inner_factory(diag)
        if base is None or diag is None or diag.config_key or not (diag.path and diag.qualname):
            return base
        target, qual = diag.path, diag.qualname

        def check(old: dict[str, str], new: dict[str, str]) -> list[str]:
            reasons = base(old, new)
            if not reasons or target not in new or target not in old:
                return reasons
            ok = allowed_import_hunks(old[target], new[target], qual)
            out = []
            for r in reasons:
                p = r.split(":")
                if (
                    p[0] == frozen.REASON
                    and len(p) == 3
                    and p[1] == target
                    and p[2].isdigit()
                    and int(p[2]) in ok
                ):
                    _note("import_line_allowed", path=target, line=int(p[2]))
                    continue
                out.append(r)
            return out

        return check

    return factory


# ---- 6. diagnose corrective retry -----------------------------------------------------------

RETRYABLE = ("model_output_malformed", "invalid_output")


def _with_note(chat_fn, note: str):
    def chat(messages, tools=None, **kw):
        if len(messages) >= 2 and "[retry-note]" not in str(messages[1].get("content")):
            messages = [
                messages[0],
                {**messages[1], "content": f"{messages[1]['content']}\n\n[retry-note] {note}"},
                *messages[2:],
            ]
        kw.setdefault("max_tokens", DIAG_RETRY_TOKENS)
        return chat_fn(messages, tools, **kw)

    return chat


def wrap_diagnose(inner):
    def diagnose(tc, ctx, chat_fn, usage, budget_chars, pipeline="v4"):
        chat = recorded(chat_fn, "diagnose")
        dr = inner(tc, ctx, chat, usage, budget_chars, pipeline)
        s = state()
        if (
            pipeline != "v5"
            or dr.submitted is not None
            or dr.failure_reason not in RETRYABLE
            or s.diag_retried
        ):
            return dr
        s.diag_retried = True
        errs = [str(t.get("error"))[:300] for t in dr.trace if t.get("rejected")][-2:]
        note = (
            f"Your previous attempt ended without a valid submit_diagnosis call ({dr.failure_reason})."
            + (f" The validator said: {' | '.join(errs)}." if errs else "")
            + " Keep your reasoning brief and finish by calling submit_diagnosis with arguments that satisfy its schema."
        )
        _note("diagnose_retry", reason=dr.failure_reason, validator=errs)
        dr2 = inner(tc, ctx, _with_note(chat, note), usage, budget_chars, pipeline)
        dr2.tool_calls += dr.tool_calls
        dr2.invalid_tool_calls += dr.invalid_tool_calls
        dr2.rejected += dr.rejected
        _note("diagnose_retry_result", ok=dr2.submitted is not None, reason=dr2.failure_reason)
        return dr2 if dr2.submitted is not None else dr

    diagnose.__wrapped__ = inner  # type: ignore[attr-defined]
    return diagnose


# ---- 9. config origin ------------------------------------------------------------------------


def origin_block(tc, diag) -> str:
    """Every declaration/override of the diagnosed config key and every reader, from the snapshot."""
    from traceforge.repair.config_scope import aliases

    key = getattr(diag, "config_key", None)
    ctx = getattr(tc, "ctx", None)
    read, lister = getattr(ctx, "read_file", None), getattr(ctx, "source_files", None)
    if not key or read is None or lister is None:
        return ""
    names = aliases(key, getattr(diag, "path", None) or f"lab/{tc.case.service}/x")
    pat = re.compile(
        r"(?<![A-Za-z0-9])("
        + "|".join(re.escape(n) for n in sorted(names, key=len, reverse=True))
        + r")(?![A-Za-z0-9])",
        re.I,
    )
    decl, reads = [], []
    for p in sorted(lister(tc.case))[:60]:
        text = read(tc.case, p)
        if text is None:
            continue
        for i, line in enumerate(text.splitlines(), 1):
            if not pat.search(line):
                continue
            layer = "TOML defaults" if p.endswith(".toml") else "settings/code"
            is_decl = (
                p.endswith(".toml")
                or re.match(r"\s*[A-Za-z_][\w.\-]*\s*(:[^=]+)?=", line)
                or re.match(r"\s*\[", line)
            )
            (decl if is_decl else reads).append(
                f"- {p}:{i}: {line.strip()[:140]}  [{layer if is_decl else 'reader'}]"
            )
    eff = []
    for it in tc.evidence.items:
        if it.kind in ("config", "compose"):
            for line in it.content.splitlines():
                if pat.search(line):
                    eff.append(f"- [{it.id}] {line.strip()[:160]}")
    if not (decl or reads or eff):
        return ""
    out = [
        f'<config_origin key="{key}">',
        "Where this key is declared or overridden (check every layer):",
    ]
    out += decl[:8] or ["- (no declaration found in the editable files)"]
    if eff:
        out += ["Values reported in the evidence:", *eff[:4]]
    if reads:
        out += ["Read by:", *reads[:6]]
    out.append("</config_origin>")
    return "\n".join(out)[:2400]


# ---- 8. secondary candidate -----------------------------------------------------------------

_LOC = re.compile(r"([A-Za-z0-9_./\\-]+\.py)(?::|\", line |, line )(\d+)")


def secondary_candidate(tc, diag, feedback: str | None) -> tuple[str, int] | None:
    """An editable, non-test file named by the failing test's output, other than the diagnosed one."""
    from traceforge.agent import permissions

    if permissions.mode() == "off" or not feedback:
        return None
    lister = getattr(getattr(tc, "ctx", None), "source_files", None)
    if lister is None:
        return None
    files = list(lister(tc.case))
    for m in _LOC.finditer(feedback):
        found, line = m.group(1).replace("\\", "/").lstrip("./"), int(m.group(2))
        for p in files:
            if (p.endswith(found) or found.endswith(p)) and p != getattr(diag, "path", None):
                if permissions.file_requestable(tc, p) is None:
                    return p, line
    return None


def _candidate_block(tc, path: str, line: int) -> str:
    from traceforge.agent import patch as patch_mod

    text = tc.ctx.read_file(tc.case, path)
    if text is None:
        return ""
    if len(text) <= patch_mod.FILE_CHARS:
        return patch_mod._block(path, text)
    lines = text.splitlines(keepends=True)
    a, b = max(1, line - 2 * patch_mod.WINDOW), min(len(lines), line + 2 * patch_mod.WINDOW)
    return patch_mod._block(path, "".join(lines[a - 1 : b]), (a, b))


# ---- 3 + 7 + 8 + 9. the patch request --------------------------------------------------------


def _history_text(history: list[dict]) -> str:
    rows = []
    for h in history[-MAX_HISTORY:]:
        if h["kind"] == "tested_failed":
            rows.append(
                f"Attempt {h['n']}: its edit was applied to the original files and tested; the visible tests still failed (see <visible_test_feedback>)."
            )
        elif h["kind"] == "rejected":
            rows.append(f"Attempt {h['n']}: rejected before testing: {h['why']}")
        else:
            rows.append(f"Attempt {h['n']}: no usable reply.")
    return (
        "\n<previous_attempts>\nThe files above are the ORIGINAL files; none of the edits below was kept.\n"
        + "\n".join(rows)
        + "\n</previous_attempts>\n"
    )


def build_messages(tc, diag, feedback: str | None, extra: str | None = None) -> list[dict]:
    from traceforge.agent import patch as patch_mod
    from traceforge.agent import prompting
    from traceforge.agent.evidence_view import render_evidence_v2

    s = state()
    system, user = prompting.load(prompting.PIPELINES["v5"][1])
    retry = bool(s.history)
    system = OLD_RULE.sub(NEW_RULE, system)
    system = system.replace(PLAIN_FORMAT, PLAN_FORMAT if retry else PLAIN_FORMAT)
    code = patch_mod._code(tc, diag)
    if org := origin_block(tc, diag):
        code = f"{code}\n{org}\n"
    sec = secondary_candidate(tc, diag, feedback) if retry else None
    note = ""
    if sec:
        code += _candidate_block(tc, sec[0], sec[1])
        note = (
            f"\n<secondary_candidate>\nThe failing test output passes through {sec[0]}:{sec[1]}, which is outside the "
            f"diagnosed target. If the fault is there (for example the test calls it directly), you may edit it as well. "
            "An edit outside the diagnosed target is sent to the engineer for approval; at most 2 files in total.\n</secondary_candidate>\n"
        )
        _note("secondary_candidate", path=sec[0], line=sec[1])
    fb = ""
    if retry:
        fb += _history_text(s.history)
    if feedback:
        fb += patch_mod.FEEDBACK_NOTE_V5.format(fb=feedback)
    fb += note + (f"\n{extra}\n" if extra else "")
    for k, v in {
        "service": tc.case.service,
        "cause_class": diag.cause_class,
        "target": diag.target or "",
        "rationale": diag.rationale,
        "code": code,
        "evidence": render_evidence_v2(tc.evidence),
        "feedback": fb,
    }.items():
        system, user = system.replace("{" + k + "}", v), user.replace("{" + k + "}", v)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def wrap_ask_patch(inner):
    from traceforge.agent import patch as patch_mod
    from traceforge.agent.gateway import OutputTruncated

    def ask(tc, diag, chat_fn, usage, feedback, attempt_index=0):
        if not getattr(tc, "v5", False):
            return inner(tc, diag, chat_fn, usage, feedback, attempt_index)
        s = state()
        messages = build_messages(tc, diag, feedback)
        digest = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
        if digest in s.sent:  # never send the same request twice: it returns the same reply
            _note("identical_prompt_avoided", attempt=attempt_index)
            messages = build_messages(
                tc, diag, feedback,
                f"(Attempt {len(s.history) + 1} of 3. An identical request already failed. Produce a DIFFERENT edit.)",
            )  # fmt: skip
            digest = hashlib.sha256(json.dumps(messages, sort_keys=True).encode()).hexdigest()
        s.sent.add(digest)
        chat = recorded(chat_fn, "patch")

        def send(msgs, max_tokens, idx):
            kw: dict = {"max_tokens": max_tokens}
            if idx:
                kw["attempt_index"] = idx
            resp = chat(msgs, None, **kw)
            usage.add(resp)
            return resp

        resp = send(messages, patch_mod.PATCH_MAX_OUTPUT_TOKENS, attempt_index)
        if resp.finish_reason == "length" and not (resp.content or "").strip():
            _note("truncation_retry", attempt=attempt_index)
            resp = send(
                build_messages(tc, diag, feedback, TRUNC_NOTE), RETRY_TOKENS, attempt_index + 50
            )
            if resp.finish_reason == "length" and not (resp.content or "").strip():
                raise OutputTruncated(
                    "patch reply truncated at the output-token cap with no content"
                )
        return resp.content

    ask.__wrapped__ = inner  # type: ignore[attr-defined]
    return ask


# ---- 3 + 7. the attempt loop -----------------------------------------------------------------

_PLAN = re.compile(r"<plan>(.*?)</plan>", re.S)


def parse_plan(raw: str | None) -> dict | None:
    m = _PLAN.search(raw or "")
    if not m:
        return None
    out = {}
    for line in m.group(1).splitlines():
        k, _, v = line.partition(":")
        if (
            k.strip() in ("root_cause", "targets", "change", "value_source", "expected")
            and v.strip()
        ):
            out[k.strip()] = v.strip()[:400]
    return out or None


def _value_unknown(plan: dict) -> bool:
    v = plan.get("value_source", "").strip().lower().strip(".")
    return v in ("none", "unknown", "n/a", "") or v.startswith("none ")


def wrap_run_repair(inner):
    from traceforge.agent import attempt_recovery as ar
    from traceforge.agent import permissions
    from traceforge.repair.worktree import read_base_file

    def run(*, propose_edit, **kw):
        s = state()
        s.history, s.sent, s.prev_raw = [], set(), None
        texts = []
        for p in list(kw.get("allowlist") or [])[:80]:
            if p.endswith(".py"):
                try:
                    t, link = read_base_file(kw["repo_path"], kw["base_sha"], p)
                except Exception:  # noqa: BLE001
                    continue
                if t and not link:
                    texts.append(t)
        s.vocab = vocabulary(texts)
        scope = (
            None if permissions.mode() != "off" else kw.get("scope_check")
        )  # a request is never raised twice

        def propose(c, feedback):
            if (
                s.prev_raw is not None
            ):  # classify the previous attempt (deterministic; base files only)
                try:
                    why = ar.rejection_feedback(
                        s.prev_raw, repo_path=kw["repo_path"], base_sha=kw["base_sha"],
                        allowlist=kw.get("allowlist") or [],
                        visible_test_sources=kw.get("visible_test_sources") or [], scope_check=scope,
                    )  # fmt: skip
                except Exception:  # noqa: BLE001  (never breaks a run)
                    why = None
                k = len(s.history) + 1
                if why:
                    s.history.append(
                        {"n": k, "kind": "rejected", "why": why[:600].replace("\n", " ")}
                    )
                    _note("rejection_recorded", attempt=k, why=why[:300])
                else:
                    s.history.append({"n": k, "kind": "tested_failed"})
            n = len(s.history) + 1
            raw = propose_edit(c, feedback)
            s.prev_raw = raw
            if plan := parse_plan(raw):
                _note("plan", attempt=n, plan=plan)
                if _value_unknown(plan):
                    s.flags.append(
                        {
                            "attempt": n,
                            "value_source": plan.get("value_source", "NONE"),
                            "change": plan.get("change", ""),
                        }
                    )
                    _note("value_provenance_none", attempt=n)
            return raw

        return inner(propose_edit=propose, **kw)

    run.__wrapped__ = inner  # type: ignore[attr-defined]
    return run


def apply() -> None:
    """Install the wrappers once when the flag is on; otherwise nothing changes. Call AFTER
    config_scope.apply() and BEFORE multi_target.apply() / permissions.apply()."""
    global _applied
    if _applied or not enabled():
        return
    from traceforge.agent import handoff, pipeline, repair_run
    from traceforge.repair import policy

    handoff.validate_target = wrap_validate_target(handoff.validate_target)
    repair_run.make_scope_check = wrap_scope_factory(repair_run.make_scope_check)
    policy.check_patch = wrap_check_patch(policy.check_patch)
    pipeline.diagnose = wrap_diagnose(pipeline.diagnose)
    repair_run.ask_patch = wrap_ask_patch(repair_run.ask_patch)
    repair_run.run_repair = wrap_run_repair(repair_run.run_repair)
    _applied = True
