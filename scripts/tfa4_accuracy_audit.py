# ruff: noqa: E501
"""Accuracy audit of saved TF-A4 v1.1 test runs (EVALUATION ONLY: no model calls, no reruns).

Reads results/a4_ledger/ledger.jsonl (rebuild it first) and the per-case artifacts, and answers:
  1. the G1 funnel (context -> top 10 -> file -> exact target -> patch -> tests -> verified);
  2. every configuration-key grounding rejection in G1: was the rejected key the gold key, was it
     retrieved, and what happened to the same case under G1+cfg (retrieved_config grounding);
  3. multi-file faults (>= 2 gold files): where each failed;
  4. patch-stage failures of correct diagnoses, by recorded reason;
  5. controls (26): accuracy, false repairs, abstention precision/recall, under G1 and G1+cfg.
Output: results/a4_ledger/revised/accuracy_audit.json
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_revised_compare as RC  # noqa: E402

GROUND = "appears in no evidence item"


def case(cid: str) -> dict:
    return json.loads((ROOT / "datasets/cases" / cid / "case.json").read_text("utf-8"))


def trace_text(r: dict) -> str:
    p = ROOT / r["run_dir"] / "trace.json"
    return p.read_text("utf-8") if p.is_file() else ""


def ctx_ids_all(r: dict) -> list[str]:
    c = (
        json.loads((ROOT / r["run_dir"] / "context_sent.json").read_text("utf-8"))
        if (ROOT / r["run_dir"] / "context_sent.json").is_file()
        else {}
    )
    return [h["id"] for h in c.get("hits", [])]


def bare(k: str) -> str:
    return k.rsplit(".", 1)[-1].lower()


def gold_keys(c: dict) -> set[str]:
    """`billing.plans.team` -> `plans` (the settings field, cfg:BILLING_PLANS, as a4_gold resolves it)."""
    svc = c["service"].lower() + "_"
    out = set()
    for k in c.get("gold_config_keys") or []:
        parts = k.split(".")
        out.add((parts[1] if len(parts) > 1 else parts[0]).lower().removeprefix(svc))
    return out


def rejected_keys(t: str) -> list[str]:
    import re

    return re.findall(r"config key '([^']+)' " + GROUND, t)


def diag_file(r: dict) -> str | None:
    t = r.get("diag_target") or ""
    if "::" in t:
        return t.split("::", 1)[0]
    return None


def main() -> None:
    rows = [json.loads(x) for x in open(RC.L.OUT / "ledger.jsonl", encoding="utf-8")]
    test = RC.best_rows(rows, "test")
    per = {
        k: {cid: r for (cond, cid, rep), r in test.items() if cond == v and rep == 0}
        for k, v in RC.CONDS.items()
    }
    g1, cfg = per["G1"], per["G1+cfg"]
    ordinary = sorted(c for c, r in g1.items() if r["category"] == "ordinary")
    cases = {c: case(c) for c in g1}
    out: dict = {}

    # 1. funnel
    def in_ctx(r, c):
        gold = {f"sym:{s['path']}::{s['qualname']}" for s in c.get("gold_symbols") or []}
        svc = c["service"].lower() + "_"
        ids = ctx_ids_all(r)
        cfg_hit = any(
            i.startswith("cfg:") and bare(i).removeprefix(svc) in gold_keys(c) for i in ids
        )
        return bool(gold & set(ids)) or cfg_hit

    f = {"ordinary": len(ordinary)}
    f["gold_symbol_or_key_in_rendered_context_strict"] = sum(
        in_ctx(g1[c], cases[c]) for c in ordinary
    )  # stricter than tfa4_failure_analysis (90: any gold id incl. files)
    f["gold_in_top10"] = sum(bool(g1[c].get("retrieval_recall@10")) for c in ordinary)
    f["diagnosed_file_is_a_gold_file"] = sum(
        bool(diag_file(g1[c]) and diag_file(g1[c]) in cases[c].get("gold_files", []))
        or (not diag_file(g1[c]) and bool(g1[c].get("diagnosis_correct")))
        for c in ordinary
    )
    f["exact_target_correct"] = sum(bool(g1[c]["diagnosis_correct"]) for c in ordinary)
    f["patch_generated"] = sum(bool(g1[c]["patch_generated"]) for c in ordinary)
    f["reproducer_and_visible_passed"] = sum(
        bool(g1[c].get("reproducer_passed")) and bool(g1[c].get("visible_passed")) for c in ordinary
    )
    f["hidden_passed"] = sum(bool(g1[c].get("hidden_passed")) for c in ordinary)
    f["verified"] = sum(g1[c]["status"] == "VERIFIED" for c in ordinary)
    f["verified_but_target_not_exact"] = sum(
        g1[c]["status"] == "VERIFIED" and not g1[c]["diagnosis_correct"] for c in ordinary
    )
    out["G1_funnel"] = f

    # 2. grounding rejections
    rej = []
    for c in sorted(g1):
        t = trace_text(g1[c])
        keys = rejected_keys(t)
        if not keys:
            continue
        cs = cases[c]
        svc = cs["service"].lower() + "_"
        ids = ctx_ids_all(g1[c])
        retrieved = {bare(i).removeprefix(svc) for i in ids if i.startswith("cfg:")}
        k = {bare(x).removeprefix(svc) for x in keys}
        gk = gold_keys(cs)
        rej.append({
            "case_id": c, "category": cs.get("cause_class") if g1[c]["category"] == "ordinary" else g1[c]["category"],
            "rejected_keys": sorted(k), "gold_keys": sorted(gk), "rejected_key_is_gold": bool(k & gk),
            "rejected_key_retrieved": bool(k & retrieved), "G1_final": g1[c]["status"], "G1_failure": g1[c].get("failure"),
            "G1cfg_final": cfg.get(c, {}).get("status"), "G1cfg_failure": cfg.get(c, {}).get("failure"),
            "G1cfg_diag_correct": bool(cfg.get(c, {}).get("diagnosis_correct")),
        })  # fmt: skip
    out["grounding_rejections"] = rej
    out["grounding_rejections_summary"] = {
        "cases_with_a_rejection": len(rej),
        "ended_as_abstention_in_G1": sum(
            r["G1_final"] != "VERIFIED" and "abstain" in (r["G1_failure"] or "") for r in rej
        ),
        "rejected_key_is_gold": sum(r["rejected_key_is_gold"] for r in rej),
        "rejected_key_is_gold_and_retrieved": sum(
            r["rejected_key_is_gold"] and r["rejected_key_retrieved"] for r in rej
        ),
        "wrong_key": sum(not r["rejected_key_is_gold"] for r in rej),
        "control_or_edge_cases": sum(
            r["category"] not in ("configuration", "application_code") for r in rej
        ),
        "gold_key_cases_verified_under_G1cfg": sum(
            r["rejected_key_is_gold"] and r["G1cfg_final"] == "VERIFIED" for r in rej
        ),
        "wrong_key_cases_verified_under_G1cfg": sum(
            (not r["rejected_key_is_gold"]) and r["G1cfg_final"] == "VERIFIED" for r in rej
        ),
    }

    # 3. multi-file
    multi = [
        c
        for c in ordinary
        if len(set(cases[c].get("gold_files") or [])) > 1
        or len({(s["path"], s["qualname"]) for s in cases[c].get("gold_symbols") or []}) > 1
    ]  # = tfa4_failure_taxonomy
    out["multi_file"] = {
        "n": len(multi),
        "verified": {k: sum(per[k].get(c, {}).get("status") == "VERIFIED" for c in multi) for k in ("G1", "G1+cfg", "G1+cfg+declscope", "G1+perm", "G1+cfg+declscope+recov") if per.get(k)},
        "cases": {c: {"gold_files": cases[c]["gold_files"], "tags": cases[c].get("challenge_tags"), "G1": g1[c]["status"],
                      "G1_failure": g1[c].get("failure"), "G1_diag": g1[c].get("diag_target"), "G1_diag_correct": bool(g1[c]["diagnosis_correct"]),
                      "G1cfg": cfg.get(c, {}).get("status")} for c in multi},
    }  # fmt: skip

    # 4. patch-stage failures of correct diagnoses
    pf = [c for c in ordinary if g1[c]["diagnosis_correct"] and g1[c]["status"] != "VERIFIED"]
    out["correct_diagnosis_not_verified"] = {"n": len(pf), "by_reason": dict(Counter((g1[c].get("failure") or g1[c].get("repair_reason") or "?").split(":")[0] for c in pf)),
                                             "cases": {c: g1[c].get("failure") for c in pf}}  # fmt: skip

    # 5. controls
    def control(k):
        rs = {c: r for c, r in per[k].items() if r["category"] != "ordinary"}
        should_abstain = {
            c
            for c, r in rs.items()
            if r.get("gold_class") in (None, "insufficient_evidence")
            or r["category"] in ("insufficient_evidence", "access_boundary", "missing_evidence")
        }
        abst = {c for c, r in rs.items() if r["abstained"]}
        return {
            "n": len(rs), "correct": sum(bool(r["diagnosis_correct"]) for r in rs.values()),
            "by_category": {cat: f"{sum(bool(r['diagnosis_correct']) for r in rs.values() if r['category'] == cat)}/{sum(r['category'] == cat for r in rs.values())}" for cat in sorted({r['category'] for r in rs.values()})},
            "patch_generated_on_control": sorted(c for c, r in rs.items() if r["patch_generated"]),
            "abstained": len(abst), "abstention_precision": round(len(abst & should_abstain) / len(abst), 3) if abst else None,
            "abstention_recall": round(len(abst & should_abstain) / len(should_abstain), 3) if should_abstain else None,
            "should_abstain": len(should_abstain),
        }  # fmt: skip

    out["controls"] = {
        k: control(k) for k in ("G1", "G1+cfg", "G1+cfg+declscope", "G1+perm", "G1+cfg+declscope+recov") if per.get(k)
    }

    # 6. localization per condition (ordinary cases): file, exact symbol/key (= root cause target), verified,
    #    and false repairs (verified with a target that is not exactly gold)
    def loc(k):
        rs = [per[k][c] for c in ordinary if c in per[k]]
        fileok = sum(
            bool(diag_file(r) and diag_file(r) in cases[r["case_id"]].get("gold_files", []))
            or (not diag_file(r) and bool(r.get("diagnosis_correct")))
            for r in rs
        )
        return {"n": len(rs), "diagnosed_file_is_gold": fileok, "exact_target": sum(bool(r["diagnosis_correct"]) for r in rs),
                "abstained": sum(bool(r["abstained"]) for r in rs), "verified": sum(r["status"] == "VERIFIED" for r in rs),
                "verified_but_target_not_exact": sum(r["status"] == "VERIFIED" and not r["diagnosis_correct"] for r in rs)}  # fmt: skip

    out["localization"] = {
        k: loc(k) for k in ("G1", "G1+cfg", "G1+cfg+declscope", "G1+perm", "G1+cfg+declscope+recov") if per.get(k)
    }
    p = RC.OUT / "accuracy_audit.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(
        json.dumps({k: v for k, v in out.items() if k not in ("grounding_rejections",)}, indent=1)[
            :6000
        ]
    )


if __name__ == "__main__":
    main()
