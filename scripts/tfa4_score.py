# ruff: noqa: E501
"""Score TF-A4 retrieval runs (ADR 0004 §4.1a/§4.3/§5). Pure computation; runs nothing.

Input: one or more JSONL files, one row per case and method and condition:
  {"case_id": "tfa4-001", "method": "bm25", "condition": "A", "ranked": ["sym:...", "cfg:..."], "scores": [..] | null}
Ranked ids use corpus hit ids (`sym:<path>::<qual>`, `cfg:<KEY>`); a `cfg:<service>.<KEY>` id is reduced to `cfg:<KEY>`.
Gold and category come from datasets/tf-a4/retrieval[/<version>]/gold.jsonl (scorer side only).
Only `ordinary_retrieval` cases enter Recall@K/MRR/nDCG; missing-evidence, access-boundary and control
cases are counted, never scored as retrievable (their abstention metrics belong to the agent evaluation).

Output (to --out, default results/a4_retrieval/<version>): per_case.csv, summary.json, summary.md
Usage: .venv/Scripts/python.exe ../scripts/tfa4_score.py [--version v1] run1.jsonl run2.jsonl ...
"""

import argparse
import csv
import json
import random
import statistics
from collections import defaultdict
from pathlib import Path

from traceforge.retrieval_bench.a4_score import score_case
from traceforge.retrieval_bench.stats import paired_bootstrap, sign_test

ROOT = Path(__file__).resolve().parents[1]
METRICS = ("recall_any@1", "recall_any@5", "recall_any@10", "recall_strict@10", "mrr", "ndcg@10", "gold_file_acc@1")


def norm(i: str) -> str:
    if i.startswith("cfg:") and "." in i.split(":", 1)[1]:
        return "cfg:" + i.split(".", 1)[1]
    return i


def file_of(i: str) -> str | None:
    if i.startswith(("sym:", "test:")):
        return i.split(":", 1)[1].split("::")[0]
    return i  # a config key is its own "file" unit


def ci(xs: list[float], iters: int = 2000, seed: int = 4009) -> tuple[float, float]:
    rng = random.Random(seed)
    n = len(xs)
    ms = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return ms[int(0.025 * iters)], ms[int(0.975 * iters) - 1]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("runs", nargs="+", type=Path)
    ap.add_argument("--version", default="v1")
    ap.add_argument("--out", type=Path)
    a = ap.parse_args()
    gdir = ROOT / "datasets/tf-a4/retrieval" / ("" if a.version == "v1" else a.version)
    gold = {r["case_id"]: r for r in map(json.loads, open(gdir / "gold.jsonl", encoding="utf-8"))}
    out = a.out or ROOT / "results/a4_retrieval" / a.version
    out.mkdir(parents=True, exist_ok=True)
    rows, per = [], defaultdict(dict)  # (method, cond) -> case -> metrics
    counted = defaultdict(lambda: defaultdict(int))
    for f in a.runs:
        for r in map(json.loads, open(f, encoding="utf-8")):
            g = gold.get(r["case_id"])
            if g is None or g["split"] != "test":
                continue  # dev cases never enter the reported comparison
            key = (r["method"], r["condition"])
            counted[key][g["category"]] += 1
            if g["category"] != "ordinary_retrieval":
                continue
            m = score_case([norm(x) for x in r["ranked"]], set(g["gold"]), file_of, scores=r.get("scores"))
            per[key][r["case_id"]] = m
            rows.append({"case_id": r["case_id"], "method": key[0], "condition": key[1], "dev_overlap": g["dev_overlap"], **{k: m[k] for k in METRICS}})
    expected = sorted(c for c, g in gold.items() if g["split"] == "test" and g["category"] == "ordinary_retrieval")
    summary = {"version": a.version, "ordinary_cases": len(expected), "runs": {}}
    for key, cases in sorted(per.items()):
        missing = sorted(set(expected) - set(cases))
        s = {"n": len(cases), "missing_cases": missing, "categories_seen": dict(counted[key])}
        for sub, ids in (("all", sorted(cases)), ("no_dev_overlap", sorted(c for c in cases if not gold[c]["dev_overlap"]))):
            s[sub] = {}
            for k in METRICS:
                xs = [cases[c][k] for c in ids]
                lo, hi = ci(xs)
                s[sub][k] = {"mean": statistics.fmean(xs), "ci95": [lo, hi], "n": len(xs)}
        summary["runs"][f"{key[0]}|{key[1]}"] = s
    # paired comparisons on shared cases: every method pair within a condition, and A vs B per method
    pairs = []
    keys = sorted(per)
    for i, k1 in enumerate(keys):
        for k2 in keys[i + 1 :]:
            if k1[1] != k2[1] and k1[0] != k2[0]:
                continue
            shared = sorted(set(per[k1]) & set(per[k2]))
            if len(shared) < 2:
                continue
            for k in ("recall_any@10", "mrr"):
                x, y = [per[k1][c][k] for c in shared], [per[k2][c][k] for c in shared]
                pairs.append({"a": "|".join(k1), "b": "|".join(k2), "metric": k, **paired_bootstrap(x, y), "sign_test": sign_test(x, y)})
    summary["paired"] = pairs
    (out / "summary.json").write_text(json.dumps(summary, indent=1), "utf-8")
    with open(out / "per_case.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]) if rows else ["case_id"])
        w.writeheader()
        w.writerows(rows)
    lines = [f"# TF-A4 {a.version} retrieval results (ordinary_retrieval cases: {len(expected)})", "",
             "| method | cond | n | R@1 | R@5 | R@10 | strict R@10 | MRR | nDCG@10 | R@10 without dev overlap |", "|---|---|---|---|---|---|---|---|---|---|"]
    for name, s in summary["runs"].items():
        f = lambda k, sub="all", s=s: f"{s[sub][k]['mean']:.3f} [{s[sub][k]['ci95'][0]:.2f}, {s[sub][k]['ci95'][1]:.2f}]"  # noqa: E731
        m, c = name.split("|")
        lines.append(f"| {m} | {c} | {s['n']} | {f('recall_any@1')} | {f('recall_any@5')} | {f('recall_any@10')} | {f('recall_strict@10')} | {f('mrr')} | {f('ndcg@10')} | {f('recall_any@10', 'no_dev_overlap')} |")
    (out / "summary.md").write_text("\n".join(lines) + "\n", "utf-8")
    print("\n".join(lines))


main()
