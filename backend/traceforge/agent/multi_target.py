"""Bounded multi-target diagnosis (opt-in TRACEFORGE_MULTI_TARGET=on; OUTSIDE the RC1 file set).

Problem (TF-A4 failure taxonomy, 6 Dec 2026): a v5 diagnosis names exactly one target, and the
scope check rejects any edit outside it, so a fault whose repair needs coordinated edits in two
files can at best be half-fixed (multi-file faults verified 1/13 under G1).

Bounded extension, single-target behaviour unchanged:
- `submit_diagnosis` gains `secondary_targets` (at most 2). Each names a code symbol
  (path + qualname) or a config key, why it must change, and the evidence ids that support it.
  The primary target stays the root cause; secondaries are files that must change with it.
- Validation (after the frozen `handoff.validate_target` accepted the primary): a secondary must
  differ from the primary, sit on a permitted path, resolve to an existing symbol (or, for a config
  key, occur in an evidence item, the same rule as the primary), and cite existing evidence. Invalid
  secondaries are DROPPED (recorded in `dropped`), never turned into a patchable target, and never
  make the primary abstain.
- Scope: an edit is in scope if the primary's rule OR one valid secondary's rule accepts its file
  (per-file union, same frozen/declared rules). Every other file is still rejected.
- Patch prompt: the secondaries and their reasons are appended to the code block, and their files
  are shown verbatim alongside the primary's.
- Completeness: `incomplete(diag, diff)` lists declared targets whose file the final patch never
  touched; recorded with the run so a verified-but-partial multi-file repair is visible.
Tests decide verification as before; nothing here relaxes the hidden-test or review gates.
"""

from __future__ import annotations

import os
import re
from typing import Any

from pydantic import BaseModel, Field, PrivateAttr, model_validator

FLAG = "TRACEFORGE_MULTI_TARGET"
_applied = False
MAX_SECONDARY = 2


def enabled() -> bool:
    return os.environ.get(FLAG, "").strip().lower() in ("1", "on", "true", "yes")


class SecondaryTarget(BaseModel):
    path: str | None = Field(default=None, pattern=r"^[^\:]+$", max_length=300)
    qualname: str | None = Field(default=None, max_length=200)
    config_key: str | None = Field(default=None, max_length=200)
    reason: str = Field(default="", max_length=200, description="why this file must change too")
    supporting_evidence_ids: list[str] = Field(default=[], max_length=10)

    @model_validator(mode="after")
    def _shape(self):
        if not (self.config_key or (self.path and self.qualname)):
            raise ValueError("a secondary target needs config_key or path+qualname")
        return self

    @property
    def target(self) -> str:
        return self.config_key or f"{self.path}::{self.qualname}"


def _schema_class():
    from traceforge.agent.tools import SubmitDiagnosisV2

    class SubmitDiagnosisMT(SubmitDiagnosisV2):
        secondary_targets: list[SecondaryTarget] = Field(
            default=[],
            max_length=MAX_SECONDARY,
            description="ONLY if the repair needs coordinated edits in other files: up to 2 "
            "further targets (path+qualname or config_key) with a reason and evidence ids. Leave "
            "empty for a single-location fault. The main target stays the root cause.",
        )
        _dropped_secondary: list[str] = PrivateAttr(default_factory=list)  # never in the schema

    return SubmitDiagnosisMT


def secondaries(diag: Any) -> list[SecondaryTarget]:
    return list(getattr(diag, "secondary_targets", None) or [])


def validate_secondaries(tc: Any, diag: Any) -> list[str]:
    """Drop invalid secondary targets from `diag` in place; return the reasons for each drop."""
    from traceforge.agent.handoff import _source_text  # noqa: F401  (same module the frozen check uses)

    keep, dropped = [], []
    ids = {i.id for i in tc.evidence.items}
    primary = diag.target
    for s in secondaries(diag):
        why = None
        if s.target == primary or any(s.target == k.target for k in keep):
            why = "duplicate of another target"
        elif not s.supporting_evidence_ids or not set(s.supporting_evidence_ids) <= ids:
            why = "cites no existing evidence"
        elif s.path:
            if not tc.allowed_path(s.path):
                why = "path not permitted"
            elif tc.ctx.read_symbol(tc.case, s.path, s.qualname or "") is None:
                why = "symbol not found"
        elif s.config_key:
            bare = s.config_key.rsplit(".", 1)[-1].lower()
            if not any(bare in i.content.lower() for i in tc.evidence.items):
                why = "config key not in evidence"
        if why:
            dropped.append(f"{s.target}: {why}")
        else:
            keep.append(s)
    diag.secondary_targets = keep
    if hasattr(diag, "_dropped_secondary"):
        diag._dropped_secondary = dropped
    return dropped


def _path_of(reason: str) -> str:
    parts = reason.split(":")
    return parts[1] if len(parts) > 1 else ""


def union_check(checks: list):
    """Per-file union of scope checks: a file's edits are in scope when any check accepts that file;
    otherwise the most permissive check's reasons for it are kept."""
    checks = [c for c in checks if c is not None]
    if not checks:
        return None
    if len(checks) == 1:
        return checks[0]

    def check(old: dict[str, str], new: dict[str, str]) -> list[str]:
        per = [c(old, new) for c in checks]
        out = []
        for path in sorted({_path_of(r) for rs in per for r in rs}):
            mine = [[r for r in rs if _path_of(r) == path] for rs in per]
            if any(not m for m in mine):
                continue
            out += min(mine, key=len)
        return out

    return check


def _as_diag(s: SecondaryTarget):
    from types import SimpleNamespace

    return SimpleNamespace(config_key=s.config_key, path=s.path, qualname=s.qualname)


def make_scope_check(base_factory):
    def factory(diag):
        primary = base_factory(diag)
        if diag is None or not secondaries(diag):
            return primary
        return union_check([primary, *(base_factory(_as_diag(s)) for s in secondaries(diag))])

    return factory


_DIFF_FILE = re.compile(r"^\+\+\+ b/(.+)$", re.M)


def incomplete(diag: Any, diff: str | None) -> list[str]:
    """Declared code targets (primary and secondaries) whose file the final diff never touches."""
    touched = set(_DIFF_FILE.findall(diff or ""))
    targets = []
    if getattr(diag, "path", None):
        targets.append((diag.target, diag.path))
    targets += [(s.target, s.path) for s in secondaries(diag) if s.path]
    if len(targets) < 2:
        return []
    return [t for t, p in targets if p not in touched]


def apply() -> str:
    """Install the extension when the flag is on; returns "on" or "off"."""
    global _applied
    if not enabled():
        return "off"
    if _applied:
        return "on"
    _applied = True
    from traceforge.agent import handoff, patch, repair_run, tools

    cls = _schema_class()
    tools.TOOLS_V5["submit_diagnosis"] = (cls, tools.TOOLS_V5["submit_diagnosis"][1])
    frozen_validate = handoff.validate_target

    def validate_target(tc, diag):
        bad = frozen_validate(tc, diag)
        if bad is None and diag is not None and secondaries(diag):
            validate_secondaries(tc, diag)
        return bad

    handoff.validate_target = validate_target
    repair_run.make_scope_check = make_scope_check(repair_run.make_scope_check)
    frozen_code = patch._code

    def _code(tc, diag):
        text = frozen_code(tc, diag)
        extra = secondaries(diag)
        if not extra:
            return text
        lines = ["", "Secondary targets (edit these too; nothing else):"]
        lines += [f"- {s.target}: {s.reason}" for s in extra]
        for s in extra:
            if s.path and s.qualname and (code := tc.ctx.read_symbol(tc.case, s.path, s.qualname)):
                lines.append(f"File: {s.path}\n{code}")
        return text + "\n".join(lines)

    patch._code = _code
    return "on"
