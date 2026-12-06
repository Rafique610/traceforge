# ruff: noqa: E501
"""Failure taxonomy of one recorded condition (EVALUATION ONLY: reads gold labels). No model calls.

Maps every ordinary case of a condition to one failure category, using only recorded artifacts:
results/a4_ledger/failure_analysis/<tag>/per_case.csv (earliest-stage analysis), the frozen manifest
(gold files/symbols, dependency_path, distance, difficulty, tags) and results/a4_ledger/ledger.jsonl.
A category is assigned only when the recorded data supports it; otherwise the case is "unknown".
Also reports the stage funnel and verified-repair rate by distance/difficulty/multi-file.

  python scripts/tfa4_failure_taxonomy.py baseten_g1 "G1/hybrid/v5/incident_only"
Output: results/a4_ledger/failure_analysis/<tag>/taxonomy.json
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "baseten:zai-org/GLM-5.3-Flash"

CATS = {
    "C01": "relevant code never retrieved (gold not in context)",
    "C02": "correct file retrieved, wrong function/chunk diagnosed",
    "C04": "root cause misidentified (different file, off the dependency chain)",
    "C05": "symptom or intermediate step mistaken for root cause (target on the gold dependency chain)",
    "C06": "cross-file dependency not followed (multi-file fault, only part of it diagnosed)",
    "C07": "correct diagnosis, patch failed reproducer/visible tests",
    "C08": "patch incomplete: passed visible tests, failed hidden tests",
    "C09": "patch did not apply (edit did not match the file)",
    "C12": "patch rejected by the scope/test-literal safety policy",
    "C15a": "abstained: config key rejected by the grounding validator (key absent from incident-only evidence)",
    "C15b": "abstained: model produced no valid tool call / invalid arguments",
    "C15c": "abstained: diagnosis tool budget exhausted",
    "C15d": "output truncated at the token cap",
    "unknown": "insufficient recorded evidence to classify",
}


def sym_of(target: str) -> tuple[str, str] | None:
    if target and target.startswith("sym:") and "::" in target:
        p, q = target[4:].split("::", 1)
        return p, q
    return None


def main(tag: str, cond: str) -> None:
    out_dir = ROOT / "results/a4_ledger/failure_analysis" / tag
    rows = list(csv.DictReader(open(out_dir / "per_case.csv", encoding="utf-8")))
    man = {c["case_id"]: c for c in json.load(open(ROOT / "datasets/manifests/tf-a4-v1.1.json", encoding="utf-8"))}
    sys.path.insert(0, str(ROOT / "scripts"))
    import tfa4_revised_compare as R

    ledger = [json.loads(x) for x in open(ROOT / "results/a4_ledger/ledger.jsonl", encoding="utf-8")]
    led = {cid: r for (k, cid, rep), r in R.best_rows(ledger, "test").items() if k == f"{cond}/{MODEL}" and rep == 0}
    per, cats = {}, Counter()
    strata = defaultdict(lambda: [0, 0])
    funnel = Counter()
    for r in rows:
        if r["category"] != "ordinary":
            continue
        cid, c = r["case_id"], man[r["case_id"]]
        ok = r["outcome"] == "TEST_VERIFIED_IN_LAB"
        gfiles = set(c["gold_files"])
        gsyms = {(s["path"], s["qualname"]) for s in c["gold_symbols"]}
        multi = len(gfiles) > 1 or len(gsyms) > 1
        for k in (f"distance={c['distance']}", f"difficulty={c['difficulty']}", f"cause={c['cause_class']}", f"multi_file={multi}"):
            strata[k][0] += 1
            strata[k][1] += ok
        lr = led.get(cid, {})
        funnel["cases"] += 1
        funnel["gold in context"] += r["gold_in_context"] == "True"
        funnel["gold in top 10"] += r["gold_in_top10"] == "True"
        tgt = r["diagnosed_target"] or ""
        s = sym_of(tgt)
        funnel["diagnosed file correct"] += bool(s and s[0] in gfiles) or (tgt.startswith("cfg:") and r["diagnosis_correct"] == "True")
        funnel["diagnosed symbol/key correct"] += r["diagnosis_correct"] == "True"
        funnel["patch generated"] += bool(lr.get("patch_generated"))
        funnel["patch applied"] += bool(lr.get("repair_applied"))
        funnel["reproducer passed"] += bool(lr.get("reproducer_passed"))
        funnel["visible suite passed"] += bool(lr.get("visible_passed"))
        funnel["hidden suite passed"] += bool(lr.get("hidden_passed"))
        funnel["regression check failed"] += lr.get("regression_passed") is False
        funnel["verified repair"] += ok
        if ok:
            continue
        fc, rr = r["failure_category"], r["repair_reason"] or ""
        chain = [p.split(".")[-1] for p in (c.get("dependency_path") or [])]
        if r["gold_in_context"] != "True" and r["diagnosis_correct"] != "True":
            k = "C01"
        elif r["abstained"] == "True" or fc.startswith("abstained"):
            k = "C15a" if r["config_key_rejected"] == "True" else "C15c" if "budget" in fc else "C15b" if ("invalid_output" in fc or "malformed" in fc) else "unknown"
        elif r["diagnosis_correct"] == "True":
            k = ("C08" if "hidden_failed" in fc or "hidden_failed" in rr else "C07" if "visible_failed" in fc or "visible_failed" in rr
                 else "C09" if "no_match" in fc else "C12" if ("test_literal" in fc or "edit_outside" in fc) else "C15d" if "truncated" in fc else "unknown")  # fmt: skip
        elif s:
            q = s[1].split(".")[-1]
            if multi and (s[0], s[1]) in gsyms:
                k = "C06"
            elif s[0] in gfiles:
                k = "C02"
            elif q in chain[:-1]:
                k = "C05"
            else:
                k = "C04"
        elif tgt.startswith("cfg:"):
            k = "C05" if tgt.rsplit(".", 1)[-1].lower() in " ".join(chain[:-1]).lower() else "C04"
        else:
            k = "C15d" if "truncated" in fc else "unknown"
        cats[k] += 1
        per[cid] = {"category": k, "earliest_stage": r["earliest"], "failure": fc, "diagnosed": tgt,
                    "gold_files": sorted(gfiles), "distance": c["distance"], "difficulty": c["difficulty"],
                    "truncated": "truncated" in fc}  # fmt: skip
    res = {"condition": cond, "categories": {k: {"label": CATS[k], "cases": v} for k, v in cats.most_common()},
           "funnel_ordinary": dict(funnel),
           "verified_by_stratum": {k: f"{v[1]}/{v[0]}" for k, v in sorted(strata.items())},
           "not_assignable_from_records": ["C03 insufficient surrounding context (context size per case is recorded, but no per-case evidence shows the context was the cause)",
                                           "C11 tests fail to reproduce (every case's reproducer was verified red before the fix at build time, so 0 by construction)",
                                           "C13 insufficient information in the case (overlaps C15a: for 35 of 53 config cases the gold key is absent from the incident text)"],
           "per_case": per}  # fmt: skip
    (out_dir / "taxonomy.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "per_case"}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
