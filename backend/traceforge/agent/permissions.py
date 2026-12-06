# ruff: noqa: E501
"""Human-authorized scope expansion (opt-in TRACEFORGE_PERMISSIONS; OUTSIDE the RC1 file set).

Problem (TF-A4 failure analysis, 6 Dec 2026): the strict v5 rules turn two kinds of possibly
legitimate repairs into silent failures:
  1. grounding: a configuration diagnosis whose key is not named in any evidence item is rejected
     (`tools.validate_diagnosis`, `handoff.validate_target`), although retrieval showed the key;
  2. patch scope: an edit to a file outside the diagnosed target is rejected
     (`repair.scope.make_scope_check`).
With permissions on, each such point raises a PermissionRequest instead, and a broker decides:
  - the product broker (permission_api.DbBroker) records it in the audit trail, shows it in the UI
    and waits for the engineer's Approve/Reject (bound to the request hash);
  - the evaluation broker (PolicyBroker) applies a declared, gold-free policy and records it.
Rules (never relaxed by an approval):
  - a request is raised only for a target the system can justify: the config key was RETRIEVED from
    the repository snapshot (a config hit in the context), or the file is a permitted, non-test file
    of the incident's service. Anything else stays a strict rejection and is recorded as blocked;
  - an approval covers exactly one key (its declaring files) or one file write bound to the SHA-256
    of the proposed new file content; a different content for that file needs a new approval;
  - a rejection stops the path: diagnosis abstains with `authorization_rejected`, or the repair
    proposes no further patch. Nothing is written before approval (the sandbox applies patches to a
    disposable worktree only after every check passed);
  - patch limits, test-file and test-literal checks, hidden tests and the hash-bound review are
    unchanged. Verification is still decided by the tests.
Without a broker in the current context (flag off, or no channel) behaviour is the frozen one.
"""

from __future__ import annotations

import contextvars
import difflib
import hashlib
import json
import os
import re
import uuid
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol

FLAG = "TRACEFORGE_PERMISSIONS"
GROUNDING_ERR = "appears in no evidence item"
OUTSIDE = "edit_outside_diagnosed_target:"
_applied = False


def mode() -> str:
    """off | policy:approve_safe | policy:reject_all | ui"""
    m = os.environ.get(FLAG, "").strip().lower()
    return m if m in ("policy:approve_safe", "policy:reject_all", "ui") else "off"


class AuthorizationDenied(Exception):
    """Raised inside the diagnosis loop when the engineer rejected the request."""


@dataclass
class PermissionRequest:
    kind: str  # config_key | file_write
    action: str  # write (an edit is requested; reading was already allowed)
    service: str
    files: list[str]
    config_key: str | None
    reason: str
    evidence: list[dict]
    intended_change: str
    dependencies: list[str]
    safety: list[str]
    binding: dict  # what the approval is bound to (file / content hashes)
    id: str = field(default_factory=lambda: str(uuid.uuid4()))

    def payload(self) -> dict:
        return asdict(self)

    @property
    def sha256(self) -> str:
        return hashlib.sha256(json.dumps(self.payload(), sort_keys=True).encode()).hexdigest()


@dataclass
class Decision:
    approved: bool
    by: str  # engineer | policy:<name> | timeout
    note: str = ""


class Broker(Protocol):
    def decide(self, req: PermissionRequest) -> Decision: ...


@dataclass
class RunState:
    broker: Broker
    grants: dict[str, str] = field(default_factory=dict)  # "key:<K>" / "file:<path>" -> binding
    log: list[dict] = field(default_factory=list)  # requests, decisions, blocked attempts
    denied: bool = False

    def record(self, req: PermissionRequest | None, decision: Decision | None, **extra) -> None:
        row = {
            "request": req.payload() if req else None,
            "request_sha256": req.sha256 if req else None,
        }
        if decision is not None:
            row["decision"] = asdict(decision)
        self.log.append(row | extra)


_state: contextvars.ContextVar[RunState | None] = contextvars.ContextVar(
    "tf_permissions", default=None
)


def begin(broker: Broker) -> RunState:
    st = RunState(broker)
    _state.set(st)
    return st


def end() -> RunState | None:
    st = _state.get()
    _state.set(None)
    return st


def current() -> RunState | None:
    return _state.get()


class PolicyBroker:
    """Evaluation stand-in for the engineer: a declared rule that never looks at gold labels.
    approve_safe approves every request the system raised (requests are only raised for
    retrieved keys and permitted files, see module doc); reject_all rejects every request."""

    def __init__(self, policy: str):
        self.policy = policy

    def decide(self, req: PermissionRequest) -> Decision:
        return Decision(self.policy == "approve_safe", f"policy:{self.policy}")


# ---- what the system can justify -------------------------------------------------------------

_DECL = re.compile(r"# (?:declared|value) in ([^\s:]+)")
_READ = re.compile(r"# read by (\w+) (\S+)")


def _bare(key: str) -> str:
    return key.rsplit(".", 1)[-1].lower()


def retrieved_config(tc: Any) -> list[Any]:
    return list(getattr(tc.ctx, "retrieved_config", None) or [])


def config_hit(tc: Any, key: str) -> Any | None:
    """The retrieved config hit naming this key (by bare name, as the frozen validator compares),
    on a permitted path of the incident's service, else None."""
    pre = tc.case.service.lower() + "_"
    want = {_bare(key), _bare(key).removeprefix(pre)}
    for h in retrieved_config(tc):
        name = h.node_id.split(":", 1)[-1].rsplit(".", 1)[-1].lower()  # cfg:billing.BILLING_X
        if {name, name.removeprefix(pre)} & want and tc.allowed_path(h.path):
            return h
    return None


def _is_test(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return "/tests/" in f"/{path}" or name.startswith("test_") or name == "conftest.py"


def file_requestable(tc: Any, path: str) -> str | None:
    """None if a write to `path` may be requested, else why not (stays a strict rejection)."""
    if not tc.allowed_path(path):
        return "path outside the incident's service"
    if _is_test(path):
        return "test files are never editable"
    return None


def _evidence(tc: Any, ids: list[str]) -> list[dict]:
    items = {i.id: i for i in tc.evidence.items}
    return [
        {"id": e, "kind": items[e].kind, "excerpt": items[e].content[:300]}
        for e in ids
        if e in items
    ]


def _sha(text: str | None) -> str:
    return hashlib.sha256((text or "").encode()).hexdigest()


def _file_text(tc: Any, path: str) -> str | None:
    read = getattr(tc.ctx, "read_file", None)
    return read(tc.case, path) if read else None


def config_request(tc: Any, args: Any, hit: Any) -> PermissionRequest:
    excerpt = getattr(hit, "excerpt", "") or ""
    files = [hit.path] + [
        f"lab/{p}" if not p.startswith("lab/") else p for p in _DECL.findall(excerpt)
    ]
    files = list(dict.fromkeys(f for f in files if tc.allowed_path(f) and not _is_test(f)))
    deps = [f"{k} {q}" for k, q in _READ.findall(excerpt)]
    return PermissionRequest(
        kind="config_key",
        action="write",
        service=tc.case.service,
        files=files,
        config_key=args.config_key,
        reason=(args.rationale or args.observed_symptom or "")[:500],
        evidence=_evidence(tc, args.supporting_evidence_ids),
        intended_change=f"Edit the value or declaration of {args.config_key} in {', '.join(files)}; no other file.",
        dependencies=deps[:10],
        safety=[
            f"The key is not named in the incident; it was found by retrieval in {hit.path}.",
            "Approval covers this key's declaring files only; the patch is still limited to 2 files and 60 changed lines and must pass the reproducer, visible and hidden tests.",
            *(["Code that reads this setting: " + ", ".join(deps[:5])] if deps else []),
        ],
        binding={
            "config_key": args.config_key,
            "files": {f: _sha(_file_text(tc, f)) for f in files},
        },
    )


def file_request(tc: Any, diag: Any, path: str, old: str, new: str) -> PermissionRequest:
    diff = "".join(
        difflib.unified_diff(old.splitlines(True), new.splitlines(True), f"a/{path}", f"b/{path}")
    )
    target = (
        getattr(diag, "config_key", None)
        or f"{getattr(diag, 'path', '')}::{getattr(diag, 'qualname', '')}"
    )
    return PermissionRequest(
        kind="file_write",
        action="write",
        service=tc.case.service,
        files=[path],
        config_key=None,
        reason=f"The proposed repair of {target} also edits {path}, which is outside the diagnosed target. "
        + (getattr(diag, "rationale", "") or "")[:300],
        evidence=_evidence(tc, list(getattr(diag, "supporting_evidence_ids", []) or [])),
        intended_change=diff[:6000],
        dependencies=[],
        safety=[
            f"Approval covers this exact content of {path} only (SHA-256 bound); a different edit asks again.",
            "Patch limits, test-file protection and hidden tests still apply.",
        ],
        binding={"file": path, "old_sha256": _sha(old), "new_sha256": _sha(new)},
    )


# ---- wrappers (installed by apply) ----------------------------------------------------------


def wrap_validate_diagnosis(frozen):
    def validate_diagnosis(args, tc):
        errs = frozen(args, tc)
        st = current()
        if st is None or not args.config_key or not any(GROUNDING_ERR in e for e in errs):
            return errs
        other = [e for e in errs if GROUNDING_ERR not in e]
        if f"key:{_bare(args.config_key)}" in st.grants:
            return other
        if other:  # fix the rest first; never ask for a diagnosis that fails other checks
            return errs
        hit = config_hit(tc, args.config_key)
        if hit is None:
            st.record(None, None, blocked=True, kind="config_key", target=args.config_key,
                      why="key was not retrieved from the repository snapshot")  # fmt: skip
            return errs
        req = config_request(tc, args, hit)
        dec = st.broker.decide(req)
        st.record(req, dec)
        if not dec.approved:
            st.denied = True
            raise AuthorizationDenied(req.id)
        st.grants[f"key:{_bare(args.config_key)}"] = req.sha256
        return other

    return validate_diagnosis


def wrap_validate_target(frozen):
    def validate_target(tc, diag):
        bad = frozen(tc, diag)
        st = current()
        if (
            bad == "unsupported_target: config key not in evidence"
            and st is not None
            and f"key:{_bare(diag.config_key)}" in st.grants
        ):
            return None
        return bad

    return validate_target


def wrap_diagnose(frozen):
    def diagnose(tc, *a, **k):
        try:
            return frozen(tc, *a, **k)
        except AuthorizationDenied:
            from traceforge.agent.diagnose import _abstain

            return _abstain(
                "authorization_rejected", 0, 0, [{"tool": "permission", "ok": False}], 0
            )

    return diagnose


def wrap_scope_factory(frozen_factory, tc_of):
    """Scope check with permission requests for edits outside the diagnosed target."""

    def factory(diag):
        base = frozen_factory(diag)
        if base is None:
            return None

        def check(old: dict[str, str], new: dict[str, str]) -> list[str]:
            reasons = base(old, new)
            st, tc = current(), tc_of()
            if st is None or tc is None or not reasons:
                return reasons
            out = []
            for path in dict.fromkeys(
                r[len(OUTSIDE) :].rsplit(":", 1)[0] for r in reasons if r.startswith(OUTSIDE)
            ):
                n_sha = _sha(new.get(path))
                if st.grants.get(f"file:{path}") == n_sha:
                    continue
                why = file_requestable(tc, path)
                if why or st.denied:
                    st.record(
                        None,
                        None,
                        blocked=True,
                        kind="file_write",
                        target=path,
                        why=why or "earlier request rejected",
                    )
                    out += [r for r in reasons if r.startswith(OUTSIDE + path)]
                    continue
                req = file_request(tc, diag, path, old.get(path, ""), new.get(path, ""))
                dec = st.broker.decide(req)
                st.record(req, dec)
                if dec.approved:
                    st.grants[f"file:{path}"] = n_sha
                else:
                    st.denied = True
                    out += [f"authorization_rejected:{path}"]
            return out + [r for r in reasons if not r.startswith(OUTSIDE)]

        return check

    return factory


_tc: contextvars.ContextVar[Any] = contextvars.ContextVar("tf_permissions_tc", default=None)


class RetrievedConfigRecorder:
    """ContextSource wrapper: remembers the config hits retrieval actually returned (the only keys
    a grounding request may name). Retrieval and evidence are unchanged."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.retrieved_config: list[Any] = []

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def retrieve(self, evidence: Any, *a: Any, **k: Any) -> Any:
        ctx = self.inner.retrieve(evidence, *a, **k)
        self.retrieved_config = [
            h for h in getattr(ctx, "hits", []) if getattr(h, "kind", None) == "config_key"
        ]
        return ctx


def wrap_sources(sources: Any) -> Any:
    if mode() == "off":
        return sources
    from dataclasses import replace

    return replace(sources, context=RetrievedConfigRecorder(sources.context))


def apply() -> str:
    """Install the wrappers when the flag is on (idempotent). Returns the mode."""
    global _applied
    m = mode()
    if m == "off" or _applied:
        return m
    _applied = True
    from traceforge.agent import handoff, patch, pipeline, repair_run, tools

    tools.validate_diagnosis = wrap_validate_diagnosis(tools.validate_diagnosis)
    handoff.validate_target = wrap_validate_target(handoff.validate_target)
    pipeline.diagnose = wrap_diagnose(pipeline.diagnose)
    repair_run.make_scope_check = wrap_scope_factory(repair_run.make_scope_check, _tc.get)
    frozen_ask = repair_run.ask_patch

    def ask_patch(tc, *a, **k):
        _tc.set(tc)
        st = current()
        if st is not None and st.denied:
            return None  # the engineer rejected: no further patch is proposed
        return frozen_ask(tc, *a, **k)

    repair_run.ask_patch = ask_patch
    _ = patch  # patch prompt unchanged
    return m


def policy_broker() -> PolicyBroker | None:
    m = mode()
    return PolicyBroker(m.split(":", 1)[1]) if m.startswith("policy:") else None
