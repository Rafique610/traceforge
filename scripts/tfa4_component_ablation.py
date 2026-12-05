# ruff: noqa: E501
"""Single-component retrieval ablations of the frozen hybrid (EVALUATION ONLY, no API calls).

Replays retrieval_next.final.rank over the recorded per-candidate signals
(results/a4_retrieval/v1.1/hybrid_features) for the 106 ordinary v1.1 test cases, conditions A and B.
Exactly one component changes per arm; everything else is the frozen live config (live.FROZEN).
Paired bootstrap (2000 resamples, seed 4009) of each arm minus FULL on per-case R@10 and RR.
Output: results/a4_retrieval/v1.1/component_ablation_single.json
"""

from __future__ import annotations

import json
import random
import sys
from dataclasses import replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_failure_analysis as FA  # noqa: E402

from traceforge.retrieval_next.final import rank  # noqa: E402
from traceforge.retrieval_next.live import FROZEN  # noqa: E402

W = FROZEN.w
ARMS = {
    "FULL (frozen: anchors+graph+hierarchy+evidence ranking)": FROZEN,
    "- semantic anchor discovery (ga=0)": replace(FROZEN, w={**W, "ga": 0.0}),
    "- evidence-anchored graph walk (gs=0)": replace(FROZEN, w={**W, "gs": 0.0}),
    "- graph entirely (gs=ga=0; = Graph OFF arm)": replace(FROZEN, w={**W, "gs": 0.0, "ga": 0.0}),
    "- direct semantic score (cos=0)": replace(FROZEN, w={**W, "cos": 0.0}),
    "- hierarchical file cut (files=inf)": replace(FROZEN, files=10**6),
    "- service-scope evidence prior (off_service=0)": replace(FROZEN, off_service=0.0),
    "+ BM25 signal (bm25=0.5)": replace(FROZEN, w={**W, "bm25": 0.5}),
}


def case_scores(cfg, cid, service, cond, gold):
    rec = json.loads((FA.FEAT / f"{cid}.json").read_text("utf-8"))["conds"].get(cond)
    if not rec:
        return 0.0, 0.0, 0.0
    order, _ = rank(rec, service, cfg, k=10)
    order = [FA.norm(h) for h in order]
    rk = next((i + 1 for i, h in enumerate(order) if h in gold), None)
    return float(rk is not None), (1.0 / rk if rk else 0.0), float(rk == 1)


def svc(g):
    for x in g["gold"]:
        p = x.split(":", 1)[1]
        if p.startswith("lab/"):
            return p.split("/")[1]
    return ""


def boot(d, it=2000, seed=4009):
    rng, n = random.Random(seed), len(d)
    m = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(it))
    return [round(m[int(0.025 * it)], 3), round(m[int(0.975 * it) - 1], 3)]


def main():
    cases = [cid for cid, g in sorted(FA.GOLD.items()) if g.get("split") == "test" and g.get("category") == "ordinary_retrieval" and (FA.FEAT / f"{cid}.json").exists()]
    out = {"population": len(cases), "note": "single-component ablations; replay over recorded features; descriptive, no tuning"}
    for cond in ("A", "B"):
        per = {}
        for name, cfg in ARMS.items():
            per[name] = [case_scores(cfg, cid, svc(FA.GOLD[cid]), cond, {FA.norm(x) for x in FA.GOLD[cid]["gold"]}) for cid in cases]
        base = per[next(iter(ARMS))]
        for name, sc in per.items():
            n = len(sc)
            row = {"R@1": round(sum(s[2] for s in sc) / n, 3), "R@10": round(sum(s[0] for s in sc) / n, 3), "MRR": round(sum(s[1] for s in sc) / n, 3)}
            if sc is not base:
                d10, drr = [a[0] - b[0] for a, b in zip(sc, base, strict=False)], [a[1] - b[1] for a, b in zip(sc, base, strict=False)]
                row |= {"dR@10": round(sum(d10) / n, 3), "dR@10_ci95": boot(d10), "dMRR": round(sum(drr) / n, 3), "dMRR_ci95": boot(drr),
                        "lost_hits": sum(a[0] < b[0] for a, b in zip(sc, base, strict=False)), "gained_hits": sum(a[0] > b[0] for a, b in zip(sc, base, strict=False))}
            out[f"{cond} | {name}"] = row
    p = ROOT / "results/a4_retrieval/v1.1/component_ablation_single.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        print(k, v)


if __name__ == "__main__":
    main()
