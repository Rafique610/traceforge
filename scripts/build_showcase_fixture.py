# ruff: noqa: E501
"""Build backend/traceforge/showcase_data/*.json from saved TF-A4 runs (no model, no sandbox).

Each fixture is one REAL recorded investigation (G1 hybrid v5, incident_only evidence) reduced to
what the incident pages show: evidence bundle, retrieval top hits, diagnosis, frozen patch and
per-attempt test counts. Everything about hidden tests is dropped (keys containing "hidden",
per-test outcome maps, symptom test items), and the result is checked: no "hidden" key, and no
hidden test function name of the case anywhere in the file.

    backend/.venv/Scripts/python.exe scripts/build_showcase_fixture.py
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RUNS = REPO / "results/final/tfa4/test/G1-hybrid-v5-incident_only-baseten-zai-org_GLM-5.3-Flash"
PERM_RUNS = (
    REPO
    / "results/final/tfa4/test"
    / "G1-hybrid_declscope_multi_toml_perm-approve_safe-v5-incident_only-baseten-zai-org_GLM-5.3-Flash"
)  # noqa: E501
OUT = REPO / "backend/traceforge/showcase_data"
HIDDEN_DIRS = [p for p in REPO.glob("datasets/**/hidden_tests") if p.is_dir()]
MAX_BYTES = 300_000

# (case, why it is in the showcase)
CASES = [
    ("tfa4-001", "verified application-code fix"),
    ("tfa4-076", "verified configuration fix"),
    ("tfa4-086", "verified configuration fix"),
    ("tfa4-088", "verified TOML configuration fix (key moved out of the wrong table)"),
    (
        "tfa4-097",
        "verified TOML fix after permission requests (approve-safe policy, no human)",
    ),
    ("tfa4-033", "patch rejected by validation (visible tests failed)"),
    ("tfa4-147", "control: runtime dependency, no patch proposed"),
    ("tfa4-160", "control: insufficient evidence, the agent abstained"),
]


def _load(d: Path, name: str):
    p = d / name
    return json.loads(p.read_text("utf-8")) if p.is_file() else None


def _strip_hidden(o):
    if isinstance(o, dict):
        return {k: _strip_hidden(v) for k, v in o.items() if "hidden" not in k.lower()}
    if isinstance(o, list):
        return [_strip_hidden(v) for v in o]
    return o


def _public_text(o):
    """The showcase never mentions the held-out suite: the wording of the recorded request texts is
    changed (not their content) so the fixture stays free of the word."""
    if isinstance(o, dict):
        return {k: _public_text(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_public_text(v) for v in o]
    if isinstance(o, str):
        return re.sub(r"visible and hidden tests|hidden tests", "the verification tests", o)
    return o


def _hidden_names(case_id: str) -> set[str]:
    names: set[str] = set()
    for d in HIDDEN_DIRS:
        for f in d.glob(f"{case_id}*"):
            files = [f] if f.is_file() else list(f.rglob("*.py"))
            for py in files:
                names |= set(re.findall(r"def (test_\w+)", py.read_text("utf-8", "replace")))
    return names


PERM_CASES = {
    "tfa4-097"
}  # recorded under the permission policy; their requests are replayed in the showcase


def build(case_id: str, why: str) -> dict:
    perm_run = case_id in PERM_CASES
    [d] = list((PERM_RUNS if perm_run else RUNS).glob(f"*/cases/{case_id}.r0"))
    meta, repair = _load(d, "run_meta.json"), _load(d, "repair.json") or {}
    ctx, sym = _load(d, "context_sent.json") or {}, _load(d, "symptom.json") or {}
    diff = (d / "patch.diff").read_text("utf-8") if (d / "patch.diff").is_file() else None
    evidence = _load(d, "evidence_v5.json")
    if diff is not None and meta.get("patch_sha256"):
        assert hashlib.sha256(diff.encode()).hexdigest() == meta["patch_sha256"], case_id
    attempts = [
        {k: a.get(k) for k in ("n", "reasons", "visible_passed", "has_diff", "counts")}
        for a in repair.get("attempts") or []
    ]
    fx = {
        "case_id": case_id,
        "source_tag": f"recorded TF-A4 run {case_id}",
        "why": why,
        "run": {
            k: meta.get(k)
            for k in (
                "provider",
                "model",
                "condition",
                "pipeline_version",
                "retrieval",
                "evidence_grounding",
                "started_at",
                "finished_at",
                "tokens_in",
                "tokens_out",
                "latency_ms",
                "failure_category",
                "patch_sha256",
            )
        }  # fmt: skip
        | {
            "code_fingerprint": (meta.get("code_fingerprint") or {}).get("sha256"),
            "run_dir": str(d.relative_to(REPO)).replace("\\", "/"),
        },  # fmt: skip
        "evidence": evidence,
        "permissions": _public_text(_load(d, "permissions.json")) if perm_run else None,
        "symptom": {"status": sym.get("status"), "counts": sym.get("counts")},
        "context": {"n_retrieved": ctx.get("n_retrieved"), "hits": (ctx.get("hits") or [])[:10]},
        "diagnosis": _load(d, "diagnosis.json"),
        "patch_diff": diff,
        "repair": {
            "outcome": repair.get("outcome"),
            "reason": repair.get("reason"),
            "signature_changed": bool(repair.get("signature_changed")),
            "attempts": attempts,
        },
    }
    fx = _strip_hidden(fx)
    text = json.dumps(fx)
    leaks = [n for n in _hidden_names(case_id) if n in text]
    assert not leaks, f"{case_id}: hidden test names in fixture: {leaks}"
    assert '"hidden' not in text.lower(), f"{case_id}: hidden key left"
    return fx


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for case_id, why in CASES:
        data = json.dumps(build(case_id, why), indent=1, ensure_ascii=False) + "\n"
        (OUT / f"{case_id}.json").write_text(data, "utf-8", newline="\n")
        total += len(data.encode())
        print(f"{case_id}: {len(data.encode())} bytes ({why})")
    print(f"total {total} bytes")
    if total > MAX_BYTES:
        print(f"fixture too large (> {MAX_BYTES} bytes)", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
