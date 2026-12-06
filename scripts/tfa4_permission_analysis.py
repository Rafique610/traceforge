# ruff: noqa: E501
"""Permission-request statistics for the G1+perm test run (EVALUATION ONLY: no model calls).

Reads results/a4_ledger/ledger.jsonl (rebuild it first) and each case's permissions.json, and reports:
  - requests raised (by kind), cases with a request, approvals, rejections, blocked attempts;
  - approve_safe outcome (measured): verified, and verified among cases that needed a request;
  - reject_all outcome (COMPUTED from the same records, ADR 0005): a rejected request stops the path
    deterministically, so a case with any raised request is not verified (diagnosis-stage request ->
    abstained); every other case keeps its measured outcome;
  - informed-reviewer bound (ANALYSIS USING GOLD LABELS, not a policy the system can run): approve a
    request only if its key or file is a gold key or file; a case is verified only if it verified under
    approve_safe and every request it raised would have been approved;
  - requests on controls (should all have been rejected) and requests that named a non-gold target.
Output: results/a4_ledger/revised/permission_analysis.json
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_accuracy_audit as A  # noqa: E402
import tfa4_revised_compare as RC  # noqa: E402

COND = "G1+perm"


def perm_log(r: dict) -> list[dict]:
    p = ROOT / r["run_dir"] / "permissions.json"
    return json.loads(p.read_text("utf-8"))["log"] if p.is_file() else []


def gold_ok(req: dict, c: dict) -> bool:
    svc = c["service"].lower() + "_"
    files = set(c.get("gold_files") or [])
    if req["kind"] == "config_key":
        key = A.bare(req["config_key"] or "").removeprefix(svc)
        return key in A.gold_keys(c) or bool(files & set(req["files"]))
    return bool(files & set(req["files"]))


def main() -> None:
    rows = [json.loads(x) for x in open(RC.L.OUT / "ledger.jsonl", encoding="utf-8")]
    test = RC.best_rows(rows, "test")
    run = {cid: r for (cond, cid, rep), r in test.items() if cond == RC.CONDS[COND] and rep == 0}
    g1 = {cid: r for (cond, cid, rep), r in test.items() if cond == RC.CONDS["G1"] and rep == 0}
    cases = {c: A.case(c) for c in run}
    ordinary = sorted(c for c, r in run.items() if r["category"] == "ordinary")
    controls = sorted(c for c in run if c not in ordinary)

    per, kinds, blocked_why = {}, Counter(), Counter()
    for c, r in run.items():
        log = perm_log(r)
        reqs = [e for e in log if e.get("request")]
        blk = [e for e in log if e.get("blocked")]
        kinds.update(e["request"]["kind"] for e in reqs)
        blocked_why.update(f"{e['kind']}: {e['why']}" for e in blk)
        per[c] = {
            "requests": [{"kind": e["request"]["kind"], "key": e["request"]["config_key"], "files": e["request"]["files"],
                          "approved": e["decision"]["approved"], "gold_consistent": gold_ok(e["request"], cases[c]),
                          "request_sha256": e["request_sha256"]} for e in reqs],
            "blocked": [{"kind": e["kind"], "target": e["target"], "why": e["why"]} for e in blk],
            "status": r["status"], "failure": r.get("failure"), "category": r["category"],
            "gold_class": r.get("gold_class"), "G1": g1.get(c, {}).get("status"),
        }  # fmt: skip

    def verified(c):
        return per[c]["status"] == "VERIFIED"

    with_req = [c for c in run if per[c]["requests"]]
    ord_req = [c for c in ordinary if per[c]["requests"]]
    out: dict = {
        "condition": RC.CONDS[COND],
        "n_cases": len(run),
        "ordinary": len(ordinary),
        "controls": len(controls),
    }
    out["requests"] = {
        "raised": sum(len(per[c]["requests"]) for c in run), "by_kind": dict(kinds),
        "cases_with_a_request": len(with_req), "ordinary_cases_with_a_request": len(ord_req),
        "control_cases_with_a_request": sorted(c for c in controls if per[c]["requests"]),
        "approved_by_policy": sum(q["approved"] for c in run for q in per[c]["requests"]),
        "rejected_by_policy": sum(not q["approved"] for c in run for q in per[c]["requests"]),
        "blocked_attempts": sum(len(per[c]["blocked"]) for c in run), "blocked_by_reason": dict(blocked_why),
        "requests_naming_a_non_gold_target_on_ordinary_cases": sum(not q["gold_consistent"] for c in ordinary for q in per[c]["requests"]),
        "requests_on_controls": sum(len(per[c]["requests"]) for c in controls),
    }  # fmt: skip
    v_app = sum(verified(c) for c in ordinary)
    v_req = sum(verified(c) for c in ord_req)
    v_rej = sum(verified(c) for c in ordinary if not per[c]["requests"])
    v_inf = sum(
        verified(c) and all(q["gold_consistent"] for q in per[c]["requests"]) for c in ordinary
    )
    g1v = sum(g1.get(c, {}).get("status") == "VERIFIED" for c in ordinary)
    out["verified_ordinary"] = {
        "G1_baseline": g1v,
        "approve_safe_measured": v_app,
        "approved_requests_that_verified_(cases)": f"{v_req}/{len(ord_req)}",
        "reject_all_computed": v_rej,
        "informed_reviewer_bound_uses_gold": v_inf,
    }
    out["paired_vs_G1_approve_safe"] = RC.mcnemar(
        [verified(c) for c in ordinary], [g1[c]["status"] == "VERIFIED" for c in ordinary]
    )
    out["paired_vs_G1_reject_all"] = RC.mcnemar(
        [verified(c) and not per[c]["requests"] for c in ordinary],
        [g1[c]["status"] == "VERIFIED" for c in ordinary],
    )
    ctrl_ok = {c: bool(run[c]["diagnosis_correct"]) for c in controls}
    should_abstain = {
        c
        for c in controls
        if run[c].get("gold_class") in (None, "insufficient_evidence")
        or run[c]["category"] in ("insufficient_evidence", "access_boundary", "missing_evidence")
    }
    rej_ctrl = {c: (c in should_abstain if per[c]["requests"] else ok) for c, ok in ctrl_ok.items()}
    out["controls"] = {"approve_safe_correct": sum(ctrl_ok.values()), "reject_all_computed_correct": sum(rej_ctrl.values()),
                       "patch_generated": sorted(c for c in controls if run[c]["patch_generated"])}  # fmt: skip
    out["cases"] = {c: per[c] for c in sorted(run) if per[c]["requests"] or per[c]["blocked"]}
    p = RC.OUT / "permission_analysis.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "cases"}, indent=1))


if __name__ == "__main__":
    main()
