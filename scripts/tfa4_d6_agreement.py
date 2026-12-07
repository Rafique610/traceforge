"""D6 round 2: recompute inter-rater agreement from the two raters' own sheets (no model, no network).

    python scripts/tfa4_d6_agreement.py            # recompute and compare with the saved file
    python scripts/tfa4_d6_agreement.py --write    # overwrite agreement_ruhan_rafique.json

Inputs: results/d6/round2/rating_sheet_{Ruhan,Rafique}_filled.csv, exactly as the raters submitted them.
Per 1-5 criterion: n (outputs scored by both), exact agreement, within-one agreement, quadratic-weighted
kappa, mean absolute difference. Trust (Y/N): exact agreement and Cohen's kappa. The bootstrap interval
(2000 resamples of outputs, fixed seed) is recomputed here with a fixed seed and is reported for
information; the comparison with the saved file covers the point estimates only.
"""

import csv
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "results/d6/round2"
CRIT = (
    "correctness",
    "groundedness",
    "explanation_clarity",
    "patch_minimality_safety",
    "patch_correctness",
)


def load(name: str) -> dict[str, dict[str, str]]:
    with open(
        D / f"rating_sheet_{name}_filled.csv", encoding="utf-8-sig", newline=""
    ) as f:
        return {r["output_id"]: r for r in csv.DictReader(f)}


def qwk(a: list[int], b: list[int]) -> float:
    cats = list(range(1, 6))
    n = len(a)
    o = {(i, j): 0.0 for i in cats for j in cats}
    for x, y in zip(a, b, strict=True):
        o[(x, y)] += 1
    ra = {i: sum(o[(i, j)] for j in cats) for i in cats}
    rb = {j: sum(o[(i, j)] for i in cats) for j in cats}
    num = den = 0.0
    for i in cats:
        for j in cats:
            w = (i - j) ** 2 / 16
            num += w * o[(i, j)]
            den += w * ra[i] * rb[j] / n
    return 1 - num / den if den else float("nan")


def kappa(a: list[str], b: list[str]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else float("nan")


def pairs(r1, r2, col):
    out = []
    for k in sorted(r1):
        x, y = r1[k][col].strip(), r2[k][col].strip()
        if x and y:
            out.append((int(x), int(y)))
    return out


def main() -> int:
    r1, r2 = load("Ruhan"), load("Rafique")
    assert set(r1) == set(r2), "the two sheets cover different outputs"
    out: dict = {}
    ids = sorted(r1)
    ta = [r1[k]["trust_Y_N"].strip().upper() for k in ids]
    tb = [r2[k]["trust_Y_N"].strip().upper() for k in ids]
    out["trust"] = {
        "n": len(ids),
        "exact": round(sum(x == y for x, y in zip(ta, tb, strict=True)) / len(ids), 3),
        "cohen_kappa": round(kappa(ta, tb), 3),
        "disagree": [k for k, x, y in zip(ids, ta, tb, strict=True) if x != y],
    }
    for c in CRIT:
        p = pairs(r1, r2, c)
        a, b = [x for x, _ in p], [y for _, y in p]
        out[c] = {
            "n": len(p),
            "exact": round(sum(x == y for x, y in p) / len(p), 3),
            "within_1": round(sum(abs(x - y) <= 1 for x, y in p) / len(p), 3),
            "quadratic_weighted_kappa": round(qwk(a, b), 3),
            "mean_abs_diff": round(sum(abs(x - y) for x, y in p) / len(p), 2),
        }
    rng = random.Random(20261207)
    vals = []
    for _ in range(2000):
        s = [rng.randrange(len(ids)) for _ in ids]
        x = [ta[i] for i in s]
        y = [tb[i] for i in s]
        k = kappa(x, y)
        if not math.isnan(k):
            vals.append(k)
    vals.sort()
    out["trust"]["bootstrap95_resampled_here"] = [
        round(vals[int(0.025 * len(vals))], 3),
        round(vals[int(0.975 * len(vals)) - 1], 3),
    ]

    saved = json.loads((D / "agreement_ruhan_rafique.json").read_text(encoding="utf-8"))
    bad = []
    for k in ("trust", *CRIT):
        for f, v in out[k].items():
            if f.startswith("bootstrap"):
                continue
            if saved[k].get(f) != v:
                bad.append((k, f, saved[k].get(f), v))
    print(json.dumps(out, indent=1))
    if "--write" in sys.argv:
        for k in ("trust", *CRIT):
            saved[k].update(
                {f: v for f, v in out[k].items() if not f.startswith("bootstrap")}
            )
        (D / "agreement_ruhan_rafique.json").write_text(
            json.dumps(saved, indent=1), encoding="utf-8"
        )
        print("written")
    elif bad:
        print("MISMATCH with saved file:", bad)
        return 1
    else:
        print("point estimates match the saved agreement_ruhan_rafique.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
