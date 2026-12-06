# ruff: noqa: E501
"""Paired retrieval comparison: TOML-as-graph-nodes ON vs OFF (EVALUATION ONLY, no API calls).

Features were extracted twice with scripts/tfa4_hybrid_features.py: the frozen run
(results/a4_retrieval/v1.1/hybrid_features) and a run with TRACEFORGE_TOML_GRAPH=on for every billing
case (hybrid_features_toml, --service billing). The only config TOML in the lab is
lab/billing/defaults.toml (pyproject.toml files are skipped) and features are extracted on the
case's own service tree, so a non-billing case's features are identical with the flag on; the
OFF features are reused for those cases. The ranking is retrieval_next.final.rank with the frozen
live config (live.FROZEN), as in tfa4_component_ablation.py; no weight is tuned.

Population: v1.1 test split, ordinary_retrieval (106 cases), conditions A and B; strata: billing,
cases whose mutation edits defaults.toml ("TOML-located"). Paired bootstrap (2000, seed 4009).
Output: results/a4_retrieval/v1.1/toml_graph_replay.json
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_failure_analysis as FA  # noqa: E402
from traceforge.retrieval_next.final import rank  # noqa: E402
from traceforge.retrieval_next.live import FROZEN  # noqa: E402

OFF = ROOT / "results/a4_retrieval/v1.1/hybrid_features"
ON = ROOT / "results/a4_retrieval/v1.1/hybrid_features_toml"
TOML = "lab/billing/defaults.toml"


def toml_located(cid: str) -> bool:
    p = ROOT / "datasets/cases" / cid / "mutation.patch"
    return p.is_file() and f"+++ b/{TOML}" in p.read_text("utf-8")


def score(feat_dir: Path, cid: str, cond: str) -> tuple[float, float]:
    rec = json.loads((feat_dir / f"{cid}.json").read_text("utf-8"))
    c = rec["conds"].get(cond)
    if not c:
        return 0.0, 0.0
    order, _ = rank(c, rec["service"], FROZEN, k=10)
    gold = {FA.norm(x) for x in FA.GOLD[cid]["gold"]}
    rk = next((i + 1 for i, h in enumerate(FA.norm(h) for h in order) if h in gold), None)
    return float(rk is not None), (1.0 / rk if rk else 0.0)


def boot(d, it=2000, seed=4009):
    rng, n = random.Random(seed), len(d)
    if not n:
        return [0.0, 0.0]
    m = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(it))
    return [round(m[int(0.025 * it)], 3), round(m[int(0.975 * it) - 1], 3)]


def main():
    cases = [
        cid
        for cid, g in sorted(FA.GOLD.items())
        if g.get("split") == "test"
        and g.get("category") == "ordinary_retrieval"
        and (OFF / f"{cid}.json").exists()
    ]
    svc = {cid: json.loads((OFF / f"{cid}.json").read_text("utf-8"))["service"] for cid in cases}
    missing = [c for c in cases if svc[c] == "billing" and not (ON / f"{c}.json").exists()]
    if missing:
        sys.exit(f"TOML features missing for {len(missing)} billing cases, e.g. {missing[:3]}")
    strata = {
        "all (106)": cases,
        "billing": [c for c in cases if svc[c] == "billing"],
        "TOML-located (mutation edits defaults.toml)": [c for c in cases if toml_located(c)],
    }
    out = {
        "population": len(cases),
        "note": __doc__.split("\n\n")[1].replace("\n", " "),
        "per_case": {},
    }
    for cond in ("A", "B"):
        off = {c: score(OFF, c, cond) for c in cases}
        on = {c: score(ON if svc[c] == "billing" else OFF, c, cond) for c in cases}
        for c in cases:
            if off[c] != on[c]:
                out["per_case"].setdefault(c, {})[cond] = {
                    "off_R@10": off[c][0],
                    "on_R@10": on[c][0],
                    "off_RR": round(off[c][1], 3),
                    "on_RR": round(on[c][1], 3),
                }
        for name, cs in strata.items():
            n = len(cs)
            d10 = [on[c][0] - off[c][0] for c in cs]
            drr = [on[c][1] - off[c][1] for c in cs]
            out[f"{cond} | {name}"] = {
                "n": n,
                "off": {"R@10": round(sum(off[c][0] for c in cs) / n, 3), "MRR": round(sum(off[c][1] for c in cs) / n, 3)},
                "on": {"R@10": round(sum(on[c][0] for c in cs) / n, 3), "MRR": round(sum(on[c][1] for c in cs) / n, 3)},
                "dR@10": round(sum(d10) / n, 3), "dR@10_ci95": boot(d10), "dMRR": round(sum(drr) / n, 3), "dMRR_ci95": boot(drr),
                "gained_hits": sum(x > 0 for x in d10), "lost_hits": sum(x < 0 for x in d10),
            }  # fmt: skip
    p = ROOT / "results/a4_retrieval/v1.1/toml_graph_replay.json"
    p.write_text(json.dumps(out, indent=1), encoding="utf-8")
    for k, v in out.items():
        if " | " in k:
            print(k, v)
    print("changed cases:", json.dumps(out["per_case"]))


if __name__ == "__main__":
    main()
