# ruff: noqa: E501
"""Forensic analysis of the diagnosis-to-repair gap in the final run (6 Dec 2026).

READ-ONLY on saved records: no model call, no network, no benchmark. Gold labels are used only to
describe failures after the fact (never at run time). Reads the ledger and the per-case run
directories (results/final/tfa4/..., git-ignored, present only where the benchmark ran).

  python scripts/tfa4_repair_forensics.py   -> results/a4_ledger/revised/repair_forensics.json

Every count in docs/d4/REPAIR_FORENSICS.md comes from this file.
"""

from __future__ import annotations

import json
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_accuracy_audit as A  # noqa: E402
import tfa4_revised_compare as RC  # noqa: E402

CONDS = ("G1", "G1+cfg+declscope", "G1+perm", "G1+cfg+declscope+recov")


def J(d: str, name: str):
    p = ROOT / d / name
    try:
        return json.loads(p.read_text("utf-8"))
    except (OSError, ValueError):
        return None


def attempt_kind(a: dict) -> str:
    if a.get("has_diff"):
        return "applied_pass" if a.get("visible_passed") else "applied_fail"
    r = " ".join(a.get("reasons") or [])
    for k in ("no_match", "edit_outside", "test_literal", "ambiguous", "patch_does_not_apply"):
        if k in r:
            return "rejected_" + k
    return "rejected_other" if r else "no_reply"


def main() -> None:
    rows = [json.loads(x) for x in open(ROOT / "results/a4_ledger/ledger.jsonl", encoding="utf-8")]
    test = RC.best_rows(rows, "test")
    per = {k: {c: r for (cond, c, rep), r in test.items() if cond == RC.CONDS[k] and rep == 0} for k in CONDS}
    fin = per["G1+cfg+declscope+recov"]
    ordinary = sorted(c for c, r in fin.items() if r["category"] == "ordinary")
    out: dict = {"ordinary": len(ordinary)}
    info: dict = {}
    for c in ordinary:
        r, g = fin[c], A.case(c)
        d = r["run_dir"]
        rep, dg = J(d, "repair.json") or {}, J(d, "diagnosis.json") or {}
        reqs = []
        try:
            reqs = [json.loads(x) for x in (ROOT / d / "requests.jsonl").read_text("utf-8").splitlines() if x.strip()]
        except OSError:
            pass
        att = [attempt_kind(a) for a in rep.get("attempts", [])]
        fail = (r.get("failure") or "").split(":")[0]
        if r["status"] == "VERIFIED":
            cat = "verified"
        elif r["status"] == "ABSTAINED" or fail == "abstained":
            cat = "abstained"
        elif fail == "output_truncated":
            cat = "output_truncated"
        elif fail == "hidden_failed":
            cat = "hidden_failed"
        elif fail in ("test_literal", "edit_outside_diagnosed_target"):
            cat = "rejected_before_test:" + fail
        else:
            cat = "visible_failed"
        pr = [q for q in reqs if q["stage"] == "patch" and q["attempt_index"] < 50]
        info[c] = {
            "cat": cat, "status": r["status"], "dx_correct": bool(r["diagnosis_correct"]), "cause_class": g["cause_class"],
            "gold_files": g["gold_files"], "multi_file": len(g["gold_files"]) >= 2, "tags": g.get("challenge_tags") or [],
            "dx_shape": f"path={int(bool(dg.get('path')))} key={int(bool(dg.get('config_key')))} qual={int(bool(dg.get('qualname')))}" if dg else "none",
            "attempts": att, "retry_prompts_identical": any(a["messages_sha256"] == b["messages_sha256"] for a, b in zip(pr, pr[1:], strict=False)),
            "patch_tokens": [q["tokens_out"] for q in reqs if q["stage"] == "patch"],
            "verified_in_other_condition": [k for k in CONDS if k != "G1+cfg+declscope+recov" and c in per[k] and per[k][c]["status"] == "VERIFIED"],
            "recovery": [e["kind"] for e in (J(d, "recovery.json") or [])],
        }
    out["per_case"] = info
    uv = {c: v for c, v in info.items() if v["cat"] != "verified"}
    out["unverified"] = len(uv)
    out["categories"] = {k: sorted(c for c, v in uv.items() if v["cat"] == k) for k in sorted({v["cat"] for v in uv.values()})}
    out["multi_file"] = {"cases": sorted(c for c, v in info.items() if v["multi_file"]), "verified": sum(1 for v in info.values() if v["multi_file"] and v["cat"] == "verified")}
    # retries: what happened to attempts 2 and 3 after a tested failure
    slots, after_fail = Counter(), []
    for c, v in info.items():
        a = v["attempts"]
        if a and a[0] == "applied_fail":
            after_fail.append(c)
            for x in a[1:]:
                slots["tested" if x.startswith("applied") else "not_tested:" + x] += 1
    out["retry_after_tested_failure"] = {"cases": len(after_fail), "slots": dict(slots), "verified_afterwards": [c for c in after_fail if info[c]["cat"] == "verified"]}
    out["verified_by_attempt"] = dict(Counter(len(v["attempts"]) for v in info.values() if v["cat"] == "verified"))
    out["cases_with_identical_retry_prompts"] = sorted(c for c, v in info.items() if v["retry_prompts_identical"])
    out["diagnosis_shape_vs_outcome"] = {k: dict(Counter(v["cat"] == "verified" for v in info.values() if v["dx_shape"] == k)) for k in sorted({v["dx_shape"] for v in info.values()})}
    out["truncation_tokens"] = {c: info[c]["patch_tokens"] for c in out["categories"].get("output_truncated", [])}
    out["unverified_verified_elsewhere"] = sorted(c for c, v in uv.items() if v["verified_in_other_condition"])
    toml = [c for c in ordinary if any(f.endswith("defaults.toml") for f in info[c]["gold_files"])]
    out["billing_toml"] = {"cases": toml, **{k: sum(per[k][c]["status"] == "VERIFIED" for c in toml if c in per[k]) for k in CONDS}}
    rec = [c for c, v in info.items() if v["recovery"]]
    out["recovery"] = {"cases": len(rec), "verified": [c for c in rec if info[c]["cat"] == "verified"], "by_first_attempt": {k: {"n": n, "verified": sum(1 for c in rec if info[c]["attempts"][:1] == [k] and info[c]["cat"] == "verified")} for k, n in Counter(info[c]["attempts"][0] for c in rec if info[c]["attempts"]).items()}}
    p = ROOT / "results/a4_ledger/revised/repair_forensics.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "per_case"}, indent=1))


if __name__ == "__main__":
    main()
