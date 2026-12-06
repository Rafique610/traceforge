"""Opt-in config-scope rule that understands layered configuration (kept OUTSIDE the RC1 file set).

Problem (found in the TF-A4 failure taxonomy, 6 Dec 2026): the frozen v5 scope check
(`repair/scope.py`) accepts a configuration edit only if every changed line contains the diagnosed
key's environment-variable name, e.g. `billing_tax_rate`. Services with pydantic `env_prefix`
declare the same key in their TOML defaults without the prefix (`tax_rate = "0.20"`), and table
values (`[plans.team]` / `base_fee = ...`) never repeat the key at all. A correct edit of the gold
declaration was therefore rejected as `edit_outside_diagnosed_target` (tfa4-087, -097, -103, -104
under `retrieved_config`).

Rule (`TRACEFORGE_CONFIG_SCOPE=declared`): a changed config line is in scope if it mentions the key
or the key without the service's env prefix (`BILLING_PLANS` -> `plans` for a file under
`lab/billing/`), or, in a TOML file, lies inside a table whose header starts with one of those names
(`[plans]`, `[plans.team]`). Everything else is still rejected; code diagnoses use the frozen rule
unchanged. The rule derives only from the diagnosis and the edited file (no case or key lists).
Default (unset) leaves the frozen behaviour byte-identical; runs record `config_scope` in run_meta.
"""

from __future__ import annotations

import os
import re

from traceforge.repair import scope as frozen

_HEADER = re.compile(r"^\s*\[\[?\s*([A-Za-z0-9_\-]+)")


def scope_mode() -> str:
    v = os.environ.get("TRACEFORGE_CONFIG_SCOPE", "").strip().lower()
    return "declared" if v == "declared" else "frozen"


def aliases(key: str, path: str) -> set[str]:
    k = key.rsplit(".", 1)[-1].lower()
    out = {k}
    parts = path.replace("\\", "/").split("/")
    svc = parts[1].lower() if len(parts) > 2 and parts[0] == "lab" else ""
    for prefix in {svc + "_", svc.replace("_", "") + "_"} - {"_"}:
        if k.startswith(prefix) and len(k) > len(prefix):
            out.add(k[len(prefix) :])
    return out


def _mentions(line: str, names: set[str]) -> bool:
    """Substring match, as the frozen rule does for the full key (so `declared` never rejects an
    edit the frozen rule accepts)."""
    low = line.lower()
    return any(n in low for n in names)


def _table_at(lines: list[str], i: int) -> str | None:
    for ln in reversed(lines[:i]):
        m = _HEADER.match(ln)
        if m:
            return m.group(1).lower()
    return None


def make_scope_check(diag):  # noqa: ANN001,ANN201 (SubmitDiagnosis -> ScopeCheck | None)
    if diag is None or not getattr(diag, "config_key", None):
        return frozen.make_scope_check(diag)
    key = diag.config_key

    def check_config(old: dict[str, str], new: dict[str, str]) -> list[str]:
        reasons: list[str] = []
        for path in sorted(new):
            names = aliases(key, path)
            base = old[path].splitlines()
            toml = path.endswith(".toml")
            for i1, _i2, olds, news in frozen._hunks(old[path], new[path]):
                table = _table_at(base, i1) if toml else None
                in_table = table is not None and table in names
                bad = [ln for ln in [*olds, *news] if ln.strip() and not _mentions(ln, names)]
                if bad and not in_table:
                    reasons.append(f"{frozen.REASON}:{path}:{i1 + 1}")
        return reasons

    return check_config


def apply() -> str:
    """Install the declared rule in the repair runner when selected; returns the active mode."""
    mode = scope_mode()
    if mode == "declared":
        from traceforge.agent import repair_run

        repair_run.make_scope_check = make_scope_check
    return mode
