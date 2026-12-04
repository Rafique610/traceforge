"""Reviewer helper: append review_log.csv rows and write decision.md from a verdict file.

Run from backend/: .venv/Scripts/python.exe ../datasets/tf-a4/review/tools/write_rows.py <verdicts.json>
Each verdict: {case_id, attempt, status, bias_label, bias_justification, note,
               rejection_reason?, steps? (overrides, step -> "FAIL: ..."), correction_history?}.
Sandbox step results come from the case's review.json (independent re-run), never from the builder.
"""

import csv
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
DS = ROOT / "datasets"
LOG = DS / "tf-a4" / "review_log.csv"
REVIEWER = "Claude (claude-opus-5-5)"
STEPS = ("reproduction", "root_cause", "gold_location", "diagnosis_label", "repair_validation",
         "regression_predefined", "regression_hidden", "leakage_audit")  # fmt: skip


def green(o):
    return o["passed"] > 0 and o["failed"] == 0 and not o["timeout"] and o["error"] is None


def main(path: str) -> None:
    verdicts = json.loads(Path(path).read_text("utf-8"))
    header = next(csv.reader(LOG.open(encoding="utf-8")))
    have = {(r["case_id"], r["attempt"]) for r in csv.DictReader(LOG.open(encoding="utf-8"))}
    now = dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    rows = []
    for v in verdicts:
        cid, n = v["case_id"], str(v["attempt"])
        if (cid, n) in have:
            sys.exit(f"{cid} attempt {n} already logged: rows are never edited")
        case = json.loads((DS / "cases" / cid / "case.json").read_text("utf-8"))
        ev = DS / "tf-a4" / "review" / cid / f"attempt-{n}"
        rep = json.loads((ev / "review.json").read_text("utf-8"))
        red = all(o["failed"] > 0 for o in rep["broken_reproducer"])
        steps = {
            "reproduction": "PASS" if red else "FAIL",
            "root_cause": "PASS",
            "gold_location": "PASS",
            "diagnosis_label": "PASS",
            "repair_validation": "PASS"
            if rep["gold_tree_equals_clean"] and all(map(green, rep["gold_reproducer"]))
            and all(p["still_red"] for p in rep["partial_fixes"]) else "FAIL",
            "regression_predefined": "PASS" if all(map(green, rep["gold_visible"])) else "FAIL",
            "regression_hidden": "PASS" if all(map(green, rep["gold_hidden"]))
            and all(o["failed"] > 0 for o in rep["broken_hidden"]) else "FAIL",
            "leakage_audit": "PASS",
        }  # fmt: skip
        steps |= v.get("steps", {})
        if v["status"] == "ACCEPT" and any(not s.startswith("PASS") for s in steps.values()):
            sys.exit(f"{cid}: ACCEPT with a non-PASS step")
        rows.append({
            "case_id": cid, "attempt": n, "review_date_utc": now, "builder": case["builder"],
            "build_assistant": case["build_assistant"], "reviewer": REVIEWER,
            "case_snapshot_sha": rep["base_sha_now"], "manifest_sha256": rep["manifest_sha256"],
            **steps, "bias_label": v["bias_label"], "bias_justification": v["bias_justification"],
            "lexical_overlap": rep["lexical_overlap"], "graph_distance":
            "none" if rep["graph_distance"] is None else rep["graph_distance"],
            "semantic_similarity": rep["semantic_similarity"], "status": v["status"],
            "evidence_ref": f"datasets/tf-a4/review/{cid}/attempt-{n}/",
            "rejection_reason": v.get("rejection_reason", ""),
            "correction_history": v.get("correction_history", ""),
        })  # fmt: skip
        note = [f"# {cid} attempt {n}: {v['status']}", "", f"Reviewer: {REVIEWER}, {now}", "",
                "## Steps", *[f"- {k}: {steps[k]}" for k in STEPS], "", "## Review note", v["note"]]  # fmt: skip
        if v.get("rejection_reason"):
            note += ["", "## Rejection reason (to the builder)", v["rejection_reason"]]
        note += ["", "## Bias audit", f"{v['bias_label']}: {v['bias_justification']}",
                 f"lexical_overlap={rep['lexical_overlap']} graph_distance={rep['graph_distance']} "
                 f"semantic_similarity={rep['semantic_similarity']}"]  # fmt: skip
        (ev / "decision.md").write_text("\n".join(note) + "\n", "utf-8")
    with LOG.open("a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, fieldnames=header, lineterminator="\n").writerows(rows)
    for r in rows:
        print(r["case_id"], r["status"], r["rejection_reason"][:90])


if __name__ == "__main__":
    main(sys.argv[1])
