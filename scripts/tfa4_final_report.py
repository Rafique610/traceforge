# ruff: noqa: E501
"""Final-run report (EVALUATION ONLY: reads saved records, never calls a model).

Condition under test: G1 + retrieved-config grounding + declared config scope + attempt recovery
(`G1/hybrid_declscope_recov/v5/retrieved_config/...`, 6 Dec 2026), compared with the earlier saved
conditions of the same frozen TF-A4 v1.1 test split. Rebuild the ledger first
(python scripts/tfa4_a4_ledger.py). Every number is copied or counted from the ledger and the
per-case artifacts; nothing is estimated and no gold label is used at runtime.

Outputs: results/a4_ledger/revised/final_run.json and final_run.md
"""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_accuracy_audit as A  # noqa: E402
import tfa4_revised_compare as RC  # noqa: E402

FINAL, PREV, BASE = "G1+cfg+declscope+recov", "G1+cfg+declscope", "G1"
CAP_USD = 5.00  # owner raised the ceiling from 4.50 to the full USD 5.00 credit on 6 Dec 2026


def diff_stats(r: dict) -> dict | None:
    p = ROOT / r["run_dir"] / "patch.diff"
    if not r.get("patch_generated") or not p.is_file():
        return None
    files, changed = set(), 0
    for line in p.read_text("utf-8", errors="replace").splitlines():
        if line.startswith("+++ "):
            files.add(re.sub(r"^[ab]/", "", line[4:].strip()))
        elif line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
            changed += 1
    tests = [f for f in files if re.search(r"(^|/)(tests?|test_[^/]*|conftest\.py)", f)]
    return {"files": len(files), "changed_lines": changed, "touches_tests": bool(tests),
            "within_limits": len(files) <= 2 and changed <= 60 and not tests}  # fmt: skip


def usage(rows: list[dict]) -> dict:
    ids = {r["run_id"] for r in rows}
    ledger = ROOT / "runs/baseten_usage.jsonl"
    spent_all = cost = 0.0
    n = ok = 0
    for x in ledger.read_text("utf-8").splitlines():
        u = json.loads(x)
        spent_all += u.get("cost_usd", 0.0)
        if u.get("run_id") in ids:
            n += 1
            ok += bool(u.get("ok"))
            cost += u.get("cost_usd", 0.0)
    lat = sorted(r["latency_ms"] for r in rows if r.get("latency_ms"))
    return {
        "provider_requests": n, "failed_requests": n - ok, "cost_usd": round(cost, 4),
        "spent_total_usd": round(spent_all, 4), "cap_usd": CAP_USD, "remaining_usd": round(CAP_USD - spent_all, 4),
        "input_tokens": sum(r["input_tokens"] or 0 for r in rows), "output_tokens": sum(r["output_tokens"] or 0 for r in rows),
        "case_latency_p50_s": round(lat[len(lat) // 2] / 1000, 1) if lat else None,
        "case_latency_p95_s": round(lat[int(len(lat) * 0.95) - 1] / 1000, 1) if lat else None,
    }  # fmt: skip


def main() -> None:
    rows = [json.loads(x) for x in open(RC.L.OUT / "ledger.jsonl", encoding="utf-8")]
    test = RC.best_rows(rows, "test")
    per = {
        k: {cid: r for (cond, cid, rep), r in test.items() if cond == v and rep == 0}
        for k, v in RC.CONDS.items()
    }
    fin, prev, base = per[FINAL], per[PREV], per[BASE]
    cases = {c: A.case(c) for c in fin}
    ordinary = sorted(c for c, r in fin.items() if r["category"] == "ordinary")
    controls = sorted(c for c in fin if c not in ordinary)
    ver = lambda r: r["status"] == "VERIFIED"  # noqa: E731
    out: dict = {"condition": RC.CONDS[FINAL], "label": "FINAL RUN (6 Dec 2026): G1 + retrieved-config grounding + declared scope + attempt recovery",
                 "cases_run": len(fin), "ordinary_run": len(ordinary), "controls_run": len(controls),
                 "interrupted": sorted(c for c, r in fin.items() if r["status"] == "INTERRUPTED")}  # fmt: skip

    def block(rs: list[dict]) -> dict:
        n = len(rs)
        return {"n": n, "verified": sum(map(ver, rs)), "diagnosis_correct": sum(bool(r["diagnosis_correct"]) for r in rs),
                "patch_generated": sum(bool(r["patch_generated"]) for r in rs), "reproducer_passed": sum(bool(r.get("reproducer_passed")) for r in rs),
                "visible_passed": sum(bool(r.get("visible_passed")) for r in rs), "hidden_passed": sum(bool(r.get("hidden_passed")) for r in rs),
                "regression_passed": sum(bool(r.get("regression_passed")) for r in rs), "abstained": sum(bool(r["abstained"]) for r in rs),
                "verified_rate": round(sum(map(ver, rs)) / n, 4) if n else None}  # fmt: skip

    o = [fin[c] for c in ordinary]
    out["ordinary"] = block(o)
    out["target"] = {"verified_needed": 85, "of": 106, "reached": out["ordinary"]["verified"] >= 85 and len(ordinary) == 106}
    out["comparison"] = {k: block([per[k][c] for c in ordinary if c in per[k]]) for k in (BASE, PREV, "G1+perm") if per.get(k)}
    pv = out["comparison"][PREV]["verified"]
    out["delta_vs_previous_best"] = {"previous": f"{pv}/106", "new": f"{out['ordinary']['verified']}/{len(ordinary)}",
                                     "absolute": out["ordinary"]["verified"] - pv,
                                     "percentage_points": round(100 * (out["ordinary"]["verified"] / max(1, len(ordinary)) - pv / 106), 1)}  # fmt: skip
    both = [c for c in ordinary if c in prev]
    out["paired_vs_previous_best"] = RC.mcnemar([ver(fin[c]) for c in both], [ver(prev[c]) for c in both])
    out["paired_vs_G1"] = RC.mcnemar([ver(fin[c]) for c in both], [ver(base[c]) for c in both if c in base])
    out["gained_vs_previous_best"] = sorted(c for c in both if ver(fin[c]) and not ver(prev[c]))
    out["lost_vs_previous_best"] = sorted(c for c in both if ver(prev[c]) and not ver(fin[c]))

    cat: dict = {}
    for c in ordinary:
        k = cases[c].get("cause_class") or "?"
        d = cat.setdefault(k, {"n": 0, "verified": 0, "diagnosis_correct": 0, "previous_best_verified": 0})
        d["n"] += 1
        d["verified"] += ver(fin[c])
        d["diagnosis_correct"] += bool(fin[c]["diagnosis_correct"])
        d["previous_best_verified"] += bool(c in prev and ver(prev[c]))
    out["by_fault_class"] = cat
    svc: dict = {}
    for c in ordinary:
        d = svc.setdefault(cases[c]["service"], {"n": 0, "verified": 0})
        d["n"] += 1
        d["verified"] += ver(fin[c])
    out["by_service"] = svc
    tags: dict = {}
    for c in ordinary:
        for t in cases[c].get("challenge_tags") or []:
            d = tags.setdefault(t, {"n": 0, "verified": 0})
            d["n"] += 1
            d["verified"] += ver(fin[c])
    out["by_challenge_tag"] = dict(sorted(tags.items()))

    # patch-limit compliance of every generated patch (policy enforces it; this re-measures the diff)
    ds = {c: diff_stats(fin[c]) for c in ordinary}
    gen = {c: d for c, d in ds.items() if d}
    out["patch_limits"] = {"patches": len(gen), "within_limits": sum(d["within_limits"] for d in gen.values()),
                           "max_changed_lines": max((d["changed_lines"] for d in gen.values()), default=0),
                           "max_files": max((d["files"] for d in gen.values()), default=0),
                           "touching_tests": sum(d["touches_tests"] for d in gen.values())}  # fmt: skip
    out["failures"] = dict(Counter((r.get("failure") or "none").split(":")[0] for r in o if not ver(r)))

    # controls (reported separately from repair)
    cs = [fin[c] for c in controls]
    should = {c for c in controls if fin[c].get("gold_class") in (None, "insufficient_evidence") or fin[c]["category"] in ("insufficient_evidence", "access_boundary", "missing_evidence")}
    abst = {c for c in controls if fin[c]["abstained"]}
    out["controls"] = {
        "n": len(cs), "of_planned": 26, "correct": sum(bool(r["diagnosis_correct"]) for r in cs),
        "by_category": {k: f"{sum(bool(r['diagnosis_correct']) for r in cs if r['category'] == k)}/{sum(r['category'] == k for r in cs)}" for k in sorted({r['category'] for r in cs})},
        "patch_generated_on_control": sorted(c for c in controls if fin[c]["patch_generated"]),
        "abstained": len(abst), "abstention_precision": round(len(abst & should) / len(abst), 3) if abst else None,
        "abstention_recall": round(len(abst & should) / len(should), 3) if should else None,
        "previous_best_controls_correct": sum(bool(prev[c]["diagnosis_correct"]) for c in controls if c in prev),
    }  # fmt: skip
    # recovery events recorded by the runs
    rec = Counter()
    touched: dict[str, list[str]] = {}
    for c in fin:
        p = ROOT / fin[c]["run_dir"] / "recovery.json"
        if p.is_file():
            for e in json.loads(p.read_text("utf-8")):
                rec[e["kind"]] += 1
                touched.setdefault(c, []).append(e["kind"])
    out["recovery_events"] = dict(rec)
    tc = [c for c in ordinary if c in touched]
    out["recovery_cases"] = {"ordinary_cases_with_a_recovery_event": len(tc), "verified_now": sum(ver(fin[c]) for c in tc),
                             "verified_in_previous_best": sum(bool(c in prev and ver(prev[c])) for c in tc),
                             "note": "Same cases, two independent live runs at temperature 0; differences include provider-side run-to-run variation, not only the recovery",
                             "cases": {c: {"events": touched[c], "now": fin[c]["status"], "previous_best": prev[c]["status"] if c in prev else None} for c in tc}}  # fmt: skip
    out["usage"] = usage(list(fin.values()))
    out["per_case"] = {c: {"execution_id": fin[c]["run_id"], "status": fin[c]["status"], "diagnosis_correct": bool(fin[c]["diagnosis_correct"]),
                           "patch_generated": bool(fin[c]["patch_generated"]), "patch": ds.get(c), "reproducer_passed": fin[c].get("reproducer_passed"),
                           "visible_passed": fin[c].get("visible_passed"), "hidden_passed": fin[c].get("hidden_passed"),
                           "regression_passed": fin[c].get("regression_passed"), "failure": fin[c].get("failure"),
                           "requests": fin[c].get("request_count"), "tokens_in": fin[c]["input_tokens"], "tokens_out": fin[c]["output_tokens"]} for c in sorted(fin)}  # fmt: skip
    p = RC.OUT / "final_run.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    md = [f"# {out['label']}", "", f"Ordinary: **{out['ordinary']['verified']}/{len(ordinary)}** verified ({out['ordinary']['verified_rate']:.1%}); target 85/106 reached: **{out['target']['reached']}**.", ""]
    md += [f"Previous best {out['delta_vs_previous_best']['previous']} -> {out['delta_vs_previous_best']['new']} ({out['delta_vs_previous_best']['absolute']:+d}, {out['delta_vs_previous_best']['percentage_points']:+.1f} pp). McNemar vs previous best: {out['paired_vs_previous_best']}.", ""]
    (RC.OUT / "final_run.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("per_case", "by_challenge_tag")}, indent=1))


if __name__ == "__main__":
    main()
