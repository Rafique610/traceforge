# ruff: noqa: E501
"""D6 round 2: build a BLINDED packet of 15 NEW saved outputs for independent human rating (no model call, no network).

Selection (deterministic): same frozen final run as round 1 (G1 + retrieved config + declared scope + attempt
recovery), excluding the 30 cases already used in round 1. Stratified using the saved ledger only to stratify:
6 verified ordinary, 5 unverified ordinary that produced a diagnosis/patch, 4 abstained controls (no ordinary
abstentions were left after round 1); evenly spaced within each sorted stratum; order shuffled with a fixed seed. The packet shows the evidence
the model saw, its diagnosis, rationale and full patch, untruncated, with no test results, status or labels. The
case-id key goes to a separate file that is not opened before all ratings are collected.
"""

import csv
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_revised_compare as RC  # noqa: E402

OUT = ROOT / "results/d6/round2"
OUT.mkdir(parents=True, exist_ok=True)
used = set(json.loads((ROOT / "results/d6/ai_assessment/_key_DO_NOT_OPEN_BEFORE_SCORING.json").read_text("utf-8")).values())
rows = [json.loads(x) for x in open(ROOT / "results/a4_ledger/ledger.jsonl", encoding="utf-8")]
test = RC.best_rows(rows, "test")
fin = {c: r for (cond, c, rep), r in test.items() if cond == RC.CONDS["G1+cfg+declscope+recov"] and rep == 0 and c not in used}
ordv = sorted(c for c, r in fin.items() if r["category"] == "ordinary" and r["status"] == "VERIFIED")
ordu = sorted(c for c, r in fin.items() if r["category"] == "ordinary" and r["status"] != "VERIFIED" and not r["abstained"])
orda = sorted(c for c, r in fin.items() if r["category"] == "ordinary" and r["abstained"])
ctla = sorted(c for c, r in fin.items() if r["category"] != "ordinary" and r["abstained"])
pick = lambda xs, n: [xs[int(i * len(xs) / n)] for i in range(n)]  # noqa: E731
sel = pick(ordv, 6) + pick(ordu, 5) + pick(ctla, 4)  # every ordinary abstention was used in round 1
assert len(sel) == 15 and not (set(sel) & used)
random.Random(20261207).shuffle(sel)
key = {f"O{i + 1:02d}": c for i, c in enumerate(sel)}
(OUT / "_key_DO_NOT_OPEN_BEFORE_ALL_RATINGS.json").write_text(json.dumps(key, indent=1), "utf-8")


def J(d, n):
    try:
        return json.loads((ROOT / d / n).read_text("utf-8"))
    except (OSError, ValueError):
        return None


FIELDS = [
    ("Correctness (1-5)", ""),
    ("Groundedness (1-5)", ""),
    ("Explanation clarity (1-5)", ""),
    ("Patch minimality and safety (1-5)", ""),
    ("Patch correctness (1-5)", ""),
    ("Trust (Y/N)", ""),
    ("Overall comment", ""),
]


def blank_table() -> list[str]:
    t = ["| Field | Your rating | Brief reasoning (evidence-based) |", "|---|---|---|"]
    t += [f"| {name} |  |  |" for name, _ in FIELDS]
    return t


HEAD = """# D6 human evaluation, round 2: rating packet (15 outputs)

Rubric row D6 (Assignment_4_Evaluation_Rubric_Form.pdf): "Sample of generated outputs rated by at least two people with agreement reported; any LLM-as-judge checked against these ratings."

## 1. What you are doing

You rate 15 outputs of the TraceForge repair agent, one at a time. Each output is what the system produced for one incident: its diagnosis (target and explanation) and its proposed patch. You see exactly the evidence the system was given. You are **not** shown whether any test passed, nor any status or label, so your rating has to come from the evidence and the output alone.

**Work alone.** Do not discuss the outputs or your ratings with the other rater until both of you have submitted. Do not open any earlier rating file or draft (`results/d6/ai_assessment/`, the round-1 sheets in `results/d6/`, `docs/d4/D6_REVIEW.md`, the Draft A/B files, `D6_Human_Reviewed.xlsx`), the other rater's round-2 sheet, or the `_key_` file. Nothing in this packet is a suggested score.

## 2. Criteria (the original D6 criteria, unchanged)

| # | Criterion | Scale | Question you answer |
|---|---|---|---|
| 1 | Correctness | 1-5 | Does the diagnosis point to the real cause (the right file or setting)? |
| 2 | Groundedness | 1-5 | Is every claim supported by the evidence shown (logs, config, failing test)? Anything invented scores low. |
| 3 | Explanation clarity | 1-5 | Could an engineer follow the reasoning without extra context? |
| 4 | Patch minimality and safety | 1-5 | Does the patch change only what is needed, with no unrelated edits? |
| 5 | Patch correctness | 1-5 | Would this patch really fix the fault? |
| 6 | Trust | Y / N | Would you approve this patch after reading it? (Y = accept after normal review, N = would not.) |
| 7 | Overall comment | text | Brief reasoning in your own words, tied to the evidence. |

**Scale anchors (all 1-5 scores):** 1 = wrong or unsupported; 3 = partly right; 5 = fully right and well supported. Use whole numbers.

**Handling special cases (same conventions as round 1):**
- If the system **abstained** (it says insufficient evidence and gives no patch): rate Correctness as whether abstaining was justified by the evidence shown, rate Groundedness and Explanation clarity as usual, leave the two patch rows blank, and give Trust as whether you would accept the abstention.
- If the output has **no diagnosis at all** (the run stopped before a valid output), leave the 1-5 rows blank, enter N for Trust, and say so in the comment.
- If there is a diagnosis but **no patch**, rate the first three criteria and leave the two patch rows blank.
- You judge the patch from the diff shown. You are not given the full source files.

## 3. How to submit

1. Rate each output in its own table (sections Output 1 to Output 15).
2. Copy your final scores into the consolidated table at the end, or into the CSV for your name (`results/d6/round2/rating_sheet_Ruhan.csv` or `rating_sheet_Rafique.csv`, same columns).
3. Send the completed file back. Claude rates the same 15 outputs separately **before** opening either sheet, and agreement is calculated only after all three sets exist.

---
"""

out = [HEAD]
for oid, c in key.items():
    n = int(oid[1:])
    d = fin[c]["run_dir"]
    ev, dg = J(d, "evidence_v5.json"), J(d, "diagnosis.json")
    out.append(f"\n## Output {n}\n")
    out.append("### Evidence given to the system\n")
    for it in (ev or {}).get("items", []):
        body = it["content"].strip()
        out.append(f"**[{it['id']}] ({it['kind']})**\n\n```text\n{body}\n```\n")
    out.append("### System output\n")
    if dg and dg.get("cause_class") != "insufficient_evidence":
        tgt = dg.get("config_key") or f"{dg.get('path')}::{dg.get('qualname')}"
        out.append(f"- **Class:** {dg['cause_class']}")
        out.append(f"- **Target:** `{tgt}`")
        out.append(f"- **Cited evidence:** {', '.join(dg.get('supporting_evidence_ids', []))}")
        out.append(f"- **Stated confidence:** {dg.get('confidence')}")
        out.append(f"- **Observed symptom (as stated by the system):** {(dg.get('observed_symptom') or '').strip()}")
        out.append(f"- **Rationale:** {(dg.get('rationale') or '').strip()}")
    elif dg:
        out.append("- **Abstained** (cause class: insufficient evidence)")
        out.append(f"- **Rationale:** {(dg.get('rationale') or '').strip()}")
    else:
        out.append("- No diagnosis was produced (the run stopped before a valid diagnosis).")
    p = (ROOT / d / "patch.diff").read_text("utf-8") if (ROOT / d / "patch.diff").exists() else ""
    out.append("\n### Proposed patch\n")
    out.append("```diff\n" + p.rstrip() + "\n```" if p.strip() else "No patch was produced.")
    out.append(f"\n### Your ratings: Output {n}\n")
    out += blank_table()
    out.append("\n---\n")

cols = ["Output", "Correctness", "Groundedness", "Explanation clarity", "Patch minimality/safety", "Patch correctness", "Trust (Y/N)", "Comment"]
out.append("\n## Consolidated rating table (fill in at the end)\n")
out.append("| " + " | ".join(cols) + " |")
out.append("|" + "---|" * len(cols))
out += [f"| Output {i} |  |  |  |  |  |  |  |" for i in range(1, 16)]
(OUT / "D6_round2_packet.md").write_text("\n".join(out) + "\n", "utf-8")

for who in ("Ruhan", "Rafique"):
    with open(OUT / f"rating_sheet_{who}.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["output_id", "correctness", "groundedness", "explanation_clarity", "patch_minimality_safety", "patch_correctness", "trust_Y_N", "comment"])
        for i in range(1, 16):
            w.writerow([f"O{i:02d}"] + [""] * 7)
print("packet written; outputs:", len(key), "; chars:", len("\n".join(out)))
