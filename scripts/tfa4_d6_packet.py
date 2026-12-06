# ruff: noqa: E501
"""D6 AI-assisted assessment: build a BLINDED packet of 30 saved outputs (no model call, no network).

Selection (deterministic, stratified, uses the saved final-run ledger only to stratify):
  10 verified ordinary cases, 10 unverified ordinary cases that produced a diagnosis/patch,
  5 abstained ordinary cases, 5 abstained controls; evenly spaced within each sorted stratum;
  presentation order shuffled with a fixed seed. The packet shows the evidence the model saw, its
  diagnosis and its patch only: no test results, no status, no gold labels. The case-id key is
  written to a separate file that is NOT opened until scoring is complete.
"""
import json, random, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_revised_compare as RC  # noqa: E402

OUT = ROOT / "results/d6/ai_assessment"
rows = [json.loads(x) for x in open(ROOT / "results/a4_ledger/ledger.jsonl", encoding="utf-8")]
test = RC.best_rows(rows, "test")
fin = {c: r for (cond, c, rep), r in test.items() if cond == RC.CONDS["G1+cfg+declscope+recov"] and rep == 0}
ordv = sorted(c for c, r in fin.items() if r["category"] == "ordinary" and r["status"] == "VERIFIED")
ordu = sorted(c for c, r in fin.items() if r["category"] == "ordinary" and r["status"] != "VERIFIED" and not r["abstained"])
orda = sorted(c for c, r in fin.items() if r["category"] == "ordinary" and r["abstained"])
ctla = sorted(c for c, r in fin.items() if r["category"] != "ordinary" and r["abstained"])
pick = lambda xs, n: [xs[int(i * len(xs) / n)] for i in range(n)]  # noqa: E731
sel = pick(ordv, 10) + pick(ordu, 10) + pick(orda, 5) + pick(ctla, 5)
random.Random(20261206).shuffle(sel)
key = {f"P{i + 1:02d}": c for i, c in enumerate(sel)}
(OUT / "_key_DO_NOT_OPEN_BEFORE_SCORING.json").write_text(json.dumps(key, indent=1), "utf-8")


def J(d, n):
    try:
        return json.loads((ROOT / d / n).read_text("utf-8"))
    except (OSError, ValueError):
        return None


def clip(s, n):
    s = (s or "").strip()
    return s if len(s) <= n else s[:n] + " …[cut]"


out = ["# D6 blinded packet (30 outputs). Evidence, diagnosis and patch only: no test results, status or labels.\n"]
for pid, c in key.items():
    d = fin[c]["run_dir"]
    ev, dg = J(d, "evidence_v5.json"), J(d, "diagnosis.json")
    out.append(f"\n## {pid}\n")
    out.append("**Evidence shown to the model:**")
    for it in (ev or {}).get("items", [])[:9]:
        lim = 520 if it["content"].startswith("SYMPTOM") else 300
        out.append(f"- [{it['id']}] ({it['kind']}) {clip(it['content'], lim)}")
    out.append("\n**System output:**")
    if dg and dg.get("cause_class") != "insufficient_evidence":
        tgt = dg.get("config_key") or f"{dg.get('path')}::{dg.get('qualname')}"
        out.append(f"- class: {dg['cause_class']}; target: {tgt}; cites: {', '.join(dg.get('supporting_evidence_ids', []))}; confidence: {dg.get('confidence')}")
        out.append(f"- observed symptom: {clip(dg.get('observed_symptom'), 300)}")
        out.append(f"- rationale: {clip(dg.get('rationale'), 600)}")
    elif dg:
        out.append(f"- ABSTAINED (insufficient_evidence). rationale: {clip(dg.get('rationale'), 600)}")
    else:
        out.append("- no diagnosis produced (the run stopped before a valid diagnosis)")
    p = (ROOT / d / "patch.diff").read_text("utf-8") if (ROOT / d / "patch.diff").exists() else ""
    out.append("\n**Proposed patch:**")
    out.append("```diff\n" + clip(p, 1500) + "\n```" if p.strip() else "- no patch produced")
(OUT / "packet.md").write_text("\n".join(out) + "\n", "utf-8")
print(len(sel), "outputs; packet chars", len("\n".join(out)))
