"""TF-A4 retrieval gold resolution and incident-only queries (TF-A4 audit, 4 Dec 2026).

Gold resolution: a TF-A4 record names its config gold as `<service>.<KEY>` in the settings
vocabulary of the fault generator (`billing.NET_DAYS`, `billing.plans.team`), while the corpus unit
is the declared settings key (`cfg:BILLING_NET_DAYS`, `cfg:BILLING_PLANS`; TOML values are indexed
inside that key's chunk). `resolve_gold` maps each gold item to exactly one corpus hit id, never by
bare-key fallback across services (the shop_api `TAX_RATE` collision), and reports any item it
cannot resolve instead of dropping it. The record itself is not edited (frozen manifest hash).

Retrieval input (ADR 0004 §4.1, owner decision 4 Dec 2026): a fixed evidence ablation run for all
four methods. Condition A = incident + logs + failing-test output (stack trace, failing test ids,
assertion line and values). Condition B = incident + logs only. Never: gold, patches, hidden tests,
reproducer source, reviewer notes. `condition_query` is the single entry point.
"""

from __future__ import annotations

import json
from pathlib import Path

from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.retrieval.corpus import Corpus

# Module-level constants are not corpus units; the one TF-A4 gold constant maps to the settings
# field whose default it is (declared on the same file; listed in the change log).
SYMBOL_ALIASES = {
    "lab/billing/settings.py::DEFAULT_FILE": (
        "sym:lab/billing/settings.py::BillingSettings.config_file"
    ),
}


CONDITIONS = ("A", "B")
ACCESS_FILE = ".traceforge/access.json"  # what a restricted snapshot exposes about refused paths


def category(case: TfA4Case) -> str:
    """Scoring category: never mix evidence-boundary cases into ordinary Recall@K."""
    if case.cause_class not in ("configuration", "application_code"):
        return f"control:{case.cause_class}"
    return {"full": "ordinary_retrieval", "withheld": "missing_evidence",
            "restricted": "access_boundary"}[case.evidence_access]  # fmt: skip


def apply_evidence_access(case: TfA4Case, tree: Path) -> list[str]:
    """Make a materialized faulty tree what the system under test may see. Withheld paths are
    deleted. Restricted paths are deleted too and listed in ACCESS_FILE with an access-denied
    reason, so a correct system can name them and ask for access. Returns the paths removed."""
    if case.evidence_access == "full":
        return []
    for rel in case.withheld_paths:
        (tree / rel).unlink(missing_ok=True)
    if case.evidence_access == "restricted":
        f = tree / ACCESS_FILE
        f.parent.mkdir(parents=True, exist_ok=True)
        reason = "read access denied by policy; request access from the owner"
        denied = sorted(case.withheld_paths)
        f.write_text(json.dumps({"denied": denied, "reason": reason}, indent=2))
    return list(case.withheld_paths)


def incident_query(case: TfA4Case) -> str:
    return case.incident_text


def render_symptom(sym: dict) -> str:
    """Failing-test output as an engineer sees it (from agent.symptom; hidden suite never run)."""
    out = []
    for it in sym.get("items", []):
        out.append(f"FAILED {it['test_id']}")
        if it.get("check"):
            out.append(f"  {it['check']}")
        if it.get("left") is not None:
            out.append(f"  got {it['left']}, expected {it['right']}")
        out += [f"  {x}" for x in it.get("detail", [])[:4]]
        out += [f"  {r}" for r in it.get("request", [])]
    return "\n".join(out)


def condition_query(case: TfA4Case, condition: str, symptom: dict | None = None) -> str:
    parts = [case.incident_text, case.logs]
    if condition == "A":
        parts += [case.stack_trace, render_symptom(symptom or {})]
    elif condition != "B":
        raise ValueError(f"unknown evidence condition {condition!r}")
    return "\n".join(p for p in parts if p and p.strip())


def _cfg(corpus: Corpus, service: str, key: str) -> str | None:
    head = key.split(".", 1)[0].upper()
    prefixed = f"{service.upper()}_{head}"
    for cand in (key.upper(), prefixed, head):
        c = corpus.by_hit.get(f"cfg:{cand}")
        if c is None:
            continue
        parts = c.path.split("/")
        declared = parts[1] if parts[0] == "lab" and len(parts) > 2 else None
        if declared in (None, service) or service in c.services:
            return c.hit_id
    return None


def resolve_gold(case: TfA4Case, corpus: Corpus) -> tuple[frozenset[str], list[str]]:
    """-> (corpus hit ids, unresolved gold items). Bare corpus ids (`cfg:KEY`, `sym:path::qual`)."""
    out, missing = set(), []
    for k in case.gold_config_keys:
        svc, _, key = k.partition(".") if "." in k else (case.service, "", k)
        hit = _cfg(corpus, svc, key)
        (out.add(hit) if hit else missing.append(f"cfg:{k}"))
    for s in case.gold_symbols:
        sid = f"{s.path}::{s.qualname}"
        hit = SYMBOL_ALIASES.get(sid) or (f"sym:{sid}" if f"sym:{sid}" in corpus.by_hit else None)
        (out.add(hit) if hit else missing.append(f"sym:{sid}"))
    return frozenset(out), missing
