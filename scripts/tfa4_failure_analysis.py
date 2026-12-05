# ruff: noqa: E501
"""Per-case failure analysis of one recorded TF-A4 agent condition (EVALUATION ONLY: reads gold).

For every case, the earliest pipeline stage at which it went wrong, plus contributing causes.
Retrieval is judged on what the model actually received (context_sent.json, ranked), against the
official resolved gold (datasets/tf-a4/retrieval/v1.1/gold.jsonl, a4_gold.resolve_gold). When the gold
location was not delivered, the retrieval sub-stage is attributed by replaying the committed final
ranker (retrieval_next.final.rank, frozen live config) over the recorded per-candidate signals of
condition A (results/a4_retrieval/v1.1/hybrid_features/<case>.json):
  gold never a candidate                       -> 1 semantic anchor discovery / candidate generation
  gold a candidate, reached by no graph walk   -> 3 graph-guided retrieval (graph never reached it)
  gold's file pruned by the file-level cut     -> 2 hierarchical retrieval
  gold survived but ranked below 10            -> 4 evidence-based ranking
The replay uses condition-A features, which approximate the live query (same anchors, same semantic
text); disagreements between replay and live are counted and reported.

Usage (from backend/): .venv/Scripts/python.exe ../scripts/tfa4_failure_analysis.py <condition-tree-glob> <out-dir>
"""

from __future__ import annotations

import csv
import glob
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from traceforge.retrieval_next.final import rank  # noqa: E402
from traceforge.retrieval_next.live import FROZEN  # noqa: E402

import tfa4_a4_ledger as L  # noqa: E402

GOLD = {json.loads(x)["case_id"]: json.loads(x) for x in open(ROOT / "datasets/tf-a4/retrieval/v1.1/gold.jsonl", encoding="utf-8")}
FEAT = ROOT / "results/a4_retrieval/v1.1/hybrid_features"
STAGES = {1: "semantic anchor discovery", 2: "hierarchical retrieval", 3: "graph-guided retrieval",
          4: "evidence ranking", 5: "diagnosis", 6: "incorrect abstention", 7: "config-evidence/grounding",
          8: "patch generation", 9: "scope/safety rejection", 10: "reproducer/visible tests",
          11: "hidden tests", 12: "output truncation/provider", 13: "other"}


def norm(i: str) -> str:
    if i.startswith("cfg:"):
        return "cfg:" + i[4:].rsplit(".", 1)[-1].upper()
    return i


def gold_set(cid: str, case: dict) -> set[str]:
    g = {norm(x) for x in GOLD.get(cid, {}).get("gold", [])}
    g |= {norm("cfg:" + k) for k in case.get("gold_config_keys", [])}
    g |= {f"sym:{s['path']}::{s['qualname']}" for s in case.get("gold_symbols", [])}
    return g


def diag_target(d: dict | None) -> str | None:
    if not d:
        return None
    if d.get("config_key"):
        return norm("cfg:" + d["config_key"])
    if d.get("path"):
        return f"sym:{d['path']}::{d.get('qualname') or ''}"
    return None


def replay_stage(cid: str, service: str, gold: set[str]) -> tuple[int, int | None]:
    p = FEAT / f"{cid}.json"
    if not p.exists():
        return 13, None
    rec = json.loads(p.read_text("utf-8"))["conds"]["A"]
    cands = {norm(h): r for h, r in rec["cands"].items() if r.get("kind") != "test"}
    hit = [h for h in cands if h in gold]
    if not hit:
        return 1, None
    order, _ = rank({"cands": {h: r for h, r in rec["cands"].items()}}, service, FROZEN, k=10_000)
    order = [norm(h) for h in order]
    rk = next((i + 1 for i, h in enumerate(order) if h in gold), None)
    if rk is not None and rk <= 10:
        return 0, rk  # replay retrieves it: the live run differed
    if all(cands[h].get("gs") is None and cands[h].get("ga") is None for h in hit):
        return 3, rk
    if rk is None:
        return 2, None  # dropped by the file-level (hierarchical) cut
    return 4, rk


def analyse(d: Path, case: dict) -> dict:
    cid, cat = case["case_id"], L.category(case)
    meta = L.jread(d / "run_meta.json") or {}
    diag = L.jread(d / "diagnosis.json")
    rep = L.jread(d / "repair.json") or {}
    ctx = L.jread(d / "context_sent.json") or {}
    trace = L.jread(d / "trace.json") or []
    gold = gold_set(cid, case)
    sent = [norm(h["id"]) for h in ctx.get("hits", [])]
    rank_live = next((i + 1 for i, h in enumerate(sent) if h in gold), None)
    tgt = diag_target(diag)
    abst = diag is None or diag.get("cause_class") == "insufficient_evidence"
    diag_ok = (not abst) and diag.get("cause_class") == case["cause_class"] and tgt in gold
    rejects = [t.get("error", "") for t in trace if isinstance(t, dict) and t.get("rejected")]
    cfg_reject = any("appears in no evidence item" in e for e in rejects)
    outcome, reason = rep.get("outcome"), (rep.get("reason") or "")
    fc = meta.get("failure_category") or ""
    row = {"case_id": cid, "category": cat, "cause_class": case["cause_class"], "outcome": outcome,
           "gold_rank_in_context": rank_live, "gold_in_top10": bool(rank_live and rank_live <= 10),
           "gold_in_context": rank_live is not None, "n_context_hits": len(sent), "diagnosed_target": tgt,
           "diagnosis_correct": diag_ok, "abstained": abst, "failure_category": fc, "repair_reason": reason[:80],
           "grounding_rejections": len(rejects), "config_key_rejected": cfg_reject,
           "tokens_out": meta.get("tokens_out"), "attempts": meta.get("attempts")}
    contrib: list[int] = []
    if not row["gold_in_top10"] and cat == "ordinary":
        st, rk = replay_stage(cid, case["service"], gold)
        row["replay_stage"], row["replay_rank"] = st, rk
        if st:
            contrib.append(st)
    if cat != "ordinary":  # controls / edge cases: the correct behaviour is not a repair
        ok = L.diagnosis_metrics(diag, case, meta)["diagnosis_correct"]
        row["diagnosis_correct"] = ok
        row["earliest_stage"] = 0 if ok else (7 if cfg_reject else (6 if abst else 5))
        row["earliest"] = "success" if ok else STAGES[row["earliest_stage"]]
        row["detail"] = f"expected {'abstain' if case['cause_class'] != 'runtime_dependency' else 'runtime_dependency'}; got {'abstain' if abst else (diag or {}).get('cause_class')}"
        row["contributing"] = ""
        return row
    if outcome == "TEST_VERIFIED_IN_LAB" and rep.get("hidden_passed") is not False:
        row["earliest_stage"], row["earliest"] = 0, "success"
    elif abst:
        if cfg_reject:
            e = 7
        elif "budget_exhausted" in fc or "malformed" in fc or "truncat" in fc:
            e = 5 if not row["gold_in_context"] else 5
        else:
            e = 6
        if not row["gold_in_context"] and e != 7:
            e = contrib[0] if contrib else e
        row["earliest_stage"] = e
    elif not diag_ok:
        row["earliest_stage"] = (contrib[0] if contrib else 5) if not row["gold_in_context"] else 5
    else:  # diagnosis correct, repair not verified
        if "output_truncated" in reason or "output_truncated" in fc:
            e = 12
        elif "outside_diagnosed_target" in reason or "test_literal" in reason:
            e = 9  # the safety/scope policy refused the edit
        elif "visible" in reason or "repro" in reason:
            e = 10  # earlier than hidden: hidden_passed is also False when visible failed
        elif "hidden" in reason or rep.get("hidden_passed") is False:
            e = 11
        elif "no_match" in reason or outcome == "NO_PATCH":
            e = 8  # no usable patch: generation or application (no_match = edit did not apply)
        else:
            e = 13
        row["earliest_stage"] = e
    if row["earliest_stage"]:
        row["earliest"] = STAGES[row["earliest_stage"]]
        if abst and "budget_exhausted" in fc:
            row["detail"] = "tool budget exhausted before a valid diagnosis"
        elif abst and "malformed" in fc:
            row["detail"] = "diagnosis output malformed (no parseable submission)"
    row["contributing"] = ";".join(STAGES[c] for c in contrib if c != row["earliest_stage"])
    return row


def main() -> None:
    tree_glob, out = sys.argv[1], Path(sys.argv[2])
    man = L.load_manifest("test")
    rows = []
    for m in sorted(glob.glob(str(Path(tree_glob) / "*" / "cases" / "tfa4-*.r0" / "run_meta.json"))):
        d = Path(m).parent
        cid = d.name.split(".r")[0]
        rows.append(analyse(d, man[cid]))
    out.mkdir(parents=True, exist_ok=True)
    keys = sorted({k for r in rows for k in r})
    with open(out / "per_case.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)
    ordn = [r for r in rows if r["category"] == "ordinary"]
    bad = [r for r in ordn if r["earliest_stage"]]
    s = {
        "cases": len(rows), "ordinary": len(ordn), "ordinary_verified": len(ordn) - len(bad),
        "earliest_stage_unsuccessful_ordinary": dict(Counter(r["earliest"] for r in bad).most_common()),
        "funnel_ordinary": {
            "gold delivered in context": sum(r["gold_in_context"] for r in ordn),
            "gold in top 10 of context": sum(r["gold_in_top10"] for r in ordn),
            "diagnosis correct": sum(r["diagnosis_correct"] for r in ordn),
            "diagnosis correct and verified": sum(r["diagnosis_correct"] and not r["earliest_stage"] for r in ordn),
            "verified with diagnosis not exactly gold": sum((not r["diagnosis_correct"]) and not r["earliest_stage"] for r in ordn),
        },
        "split": {
            "gold never retrieved (not in context)": sum(not r["gold_in_context"] for r in bad),
            "retrieved but ranked >10": sum(r["gold_in_context"] and not r["gold_in_top10"] for r in bad),
            "evidence available, diagnosis wrong (non-abstain)": sum(r["gold_in_context"] and not r["abstained"] and not r["diagnosis_correct"] for r in bad),
            "evidence available, abstained": sum(r["gold_in_context"] and r["abstained"] for r in bad),
            "diagnosis correct, patch/verification failed": sum(r["diagnosis_correct"] for r in bad),
            "  of which scope/safety rejection": sum(r["diagnosis_correct"] and r["earliest_stage"] == 9 for r in bad),
            "  of which output truncation": sum(r["diagnosis_correct"] and r["earliest_stage"] == 12 for r in bad),
            "  of which visible/reproducer failed": sum(r["diagnosis_correct"] and r["earliest_stage"] == 10 for r in bad),
            "  of which hidden failed": sum(r["diagnosis_correct"] and r["earliest_stage"] == 11 for r in bad),
            "  of which patch did not apply / no patch": sum(r["diagnosis_correct"] and r["earliest_stage"] == 8 for r in bad),
            "output_truncated cases (all ordinary)": sum("output_truncated" in (r["repair_reason"] or "") for r in ordn),
            "  of which diagnosis was wrong first": sum("output_truncated" in (r["repair_reason"] or "") and not r["diagnosis_correct"] for r in ordn),
        },
        "config_key_rejected_abstentions": sum(r["config_key_rejected"] and r["abstained"] for r in ordn),
        "config_key_rejected_with_gold_in_context": sum(r["config_key_rejected"] and r["abstained"] and r["gold_in_context"] for r in ordn),
        "contributing": dict(Counter(c for r in bad for c in r["contributing"].split(";") if c)),
        "replay_disagrees_with_live (replay retrieves, live did not)": sum(r.get("replay_stage") == 0 for r in ordn),
        "non_ordinary": {c: {"n": sum(r["category"] == c for r in rows), "correct": sum(r["category"] == c and r["earliest_stage"] == 0 for r in rows),
                             "errors": dict(Counter(r["detail"] for r in rows if r["category"] == c and r["earliest_stage"]))}
                         for c in sorted({r["category"] for r in rows} - {"ordinary"})},
    }
    (out / "summary.json").write_text(json.dumps(s, indent=1), encoding="utf-8")
    print(json.dumps(s, indent=1))


if __name__ == "__main__":
    main()
