# ruff: noqa: E501
"""Hybrid improvements, per docs/research/hybrid-improvements-preregistration.md (offline, cached).

  cfg   : CFG grid on DEV -> decision (improvements/cfg_dev.json)
  pairs --split dev|test [--cfg]: reranker (query, doc) pairs for the top 30 of the baseline (and
          of the chosen CFG arm with --cfg) -> improvements/pairs_<split>.json
  rr    : RR grid on DEV from improvements/rr_scores_dev_<model>.json -> decision (rr_dev.json)
  combo : CFG+RR on DEV vs the best single arm (only if both ADOPT)
  test  : the frozen arms on v1.1 test, once; paired stats vs the baseline; run files written
Run from backend/ with the main venv.
"""

import argparse
import json
import math
import random
import statistics
import sys
from pathlib import Path

from traceforge.retrieval_bench.a4_score import score_case
from traceforge.retrieval_next.final import Config
from traceforge.retrieval_next.improvements import Plus, rank_plus

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results/a4_retrieval/v1.1"
IMP = RES / "improvements"
QD = ROOT / "datasets/tf-a4/retrieval/v1.1"
BASE = Config(w={"cos": 0.5, "gs": 0.5, "ga": 0.5, "bm25": 0.0}, w_file=0.0, files=10, off_service=0.2)
MODELS = ("jinaai/jina-reranker-v2-base-multilingual", "Xenova/ms-marco-MiniLM-L-6-v2")


def norm(i):
    return "cfg:" + i.split(".", 1)[1] if i.startswith("cfg:") and "." in i.split(":", 1)[1] else i


def file_of(i):
    return i.split(":", 1)[1].split("::")[0] if i.startswith(("sym:", "test:")) else i


def load():
    g = {r["case_id"]: r for r in map(json.loads, open(QD / "gold.jsonl", encoding="utf-8"))}
    F = {c: json.loads((RES / "hybrid_features" / f"{c}.json").read_text("utf-8")) for c in g}
    Rl = {c: json.loads((IMP / "relations" / f"{c}.json").read_text("utf-8")) for c in g}
    Q = {}
    for cond in "AB":
        for r in map(json.loads, open(QD / f"queries_{cond}.jsonl", encoding="utf-8")):
            Q[(r["case_id"], cond)] = r["query"]
    return g, F, Rl, Q


def ids(g, split):
    return sorted(c for c, r in g.items() if r["split"] == split and r["category"] == "ordinary_retrieval")


def metrics(g, F, Rl, cases, plus, rr=None):
    out = {}
    for c in cases:
        gold = {norm(x) for x in g[c]["gold"]}
        for cond in "AB":
            r, s = rank_plus(F[c]["conds"][cond], F[c]["service"], BASE, plus, Rl[c]["readers"],
                             (rr or {}).get(c, {}).get(cond))  # fmt: skip
            m = score_case([norm(x) for x in r], gold, file_of, scores=s)
            out[(c, cond)] = {"r1": m["recall_any@1"], "r5": m["recall_any@5"], "r10": m["recall_any@10"],
                              "mrr": m["mrr"], "ndcg": m["ndcg@10"], "ranked": r}  # fmt: skip
    return out


def obj(m):
    return {k: (v["r10"] + v["mrr"]) / 2 for k, v in m.items()}


def boot(diffs, iters=2000, seed=4009):
    rng = random.Random(seed)
    n = len(diffs)
    ms = sorted(sum(diffs[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return sum(diffs) / n, ms[int(0.025 * iters)], ms[int(0.975 * iters) - 1]


def sign_p(diffs):
    pos, neg = sum(d > 0 for d in diffs), sum(d < 0 for d in diffs)
    n = pos + neg
    if n == 0:
        return 1.0
    k = min(pos, neg)
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n)


def mean_by(m, cond, key):
    v = [x[key] for (c, cd), x in m.items() if cd == cond]
    return sum(v) / len(v)


def decide(arm, base):
    oa, ob = obj(arm), obj(base)
    keys = sorted(ob)
    mean, lo, hi = boot([oa[k] - ob[k] for k in keys])
    drops = {cd: mean_by(arm, cd, "r10") - mean_by(base, cd, "r10") for cd in "AB"}
    nodrop = all(d >= -0.05 for d in drops.values())
    if lo > 0 and nodrop:
        verdict = "ADOPT"
    elif mean >= 0.03 and lo >= -0.02 and nodrop:
        verdict = "PROVISIONAL"
    else:
        verdict = "REJECT"
    return {"objective_diff": mean, "ci95": [lo, hi], "r10_change": drops, "verdict": verdict,
            "arm": {cd: {k: mean_by(arm, cd, k) for k in ("r1", "r10", "mrr")} for cd in "AB"},
            "base": {cd: {k: mean_by(base, cd, k) for k in ("r1", "r10", "mrr")} for cd in "AB"}}  # fmt: skip


def rr_load(split, model):
    p = IMP / f"rr_scores_{split}_{model.split('/')[-1]}.json"
    d = json.loads(p.read_text("utf-8"))
    return d["scores"], d["latency_s"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode")
    ap.add_argument("--split", default="dev")
    ap.add_argument("--cfg", action="store_true")
    a = ap.parse_args()
    g, F, Rl, Q = load()
    dev = ids(g, "dev")
    base_dev = metrics(g, F, Rl, dev, Plus())
    if a.mode == "cfg":
        res = []
        for lam in (0.25, 0.5, 1.0):
            for mu in (0.0, 0.25):
                p = Plus(lam=lam, mu=mu)
                d = decide(metrics(g, F, Rl, dev, p), base_dev)
                res.append({"plus": p.label(), "lam": lam, "mu": mu, **d})
        best = max(res, key=lambda x: (x["objective_diff"], -x["lam"], -x["mu"]))
        out = {"grid": res, "chosen": best, "decision": best["verdict"]}
        (IMP / "cfg_dev.json").write_text(json.dumps(out, indent=1), "utf-8")
        print(json.dumps({k: best[k] for k in ("plus", "objective_diff", "ci95", "r10_change", "verdict")}, indent=1))
    elif a.mode == "pairs":
        cases = ids(g, a.split)
        cp = json.loads((IMP / "cfg_dev.json").read_text("utf-8"))["chosen"]
        plist = [Plus()] + ([Plus(lam=cp["lam"], mu=cp["mu"])] if a.cfg else [])
        out = {}
        for c in cases:
            for cond in "AB":
                docs = {}
                for p in plist:
                    r, _ = rank_plus(F[c]["conds"][cond], F[c]["service"], BASE, p, Rl[c]["readers"], k=30)
                    for h in r:
                        docs[h] = Rl[c]["texts"].get(h, h)
                out.setdefault(c, {})[cond] = {"query": Q[(c, cond)][:2000], "docs": docs}
        (IMP / f"pairs_{a.split}.json").write_text(json.dumps(out), "utf-8")
        print("pairs", sum(len(v["docs"]) for x in out.values() for v in x.values()))
    elif a.mode == "rr":
        res = []
        for model in MODELS:
            sc, lat = rr_load("dev", model)
            for alpha in (0.5, 1.0):
                p = Plus(alpha=alpha)
                d = decide(metrics(g, F, Rl, dev, p, sc), base_dev)
                res.append({"model": model, "alpha": alpha, "latency_p50_s": statistics.median(lat),
                            "latency_p95_s": sorted(lat)[int(0.95 * len(lat)) - 1], **d})  # fmt: skip
        best = max(res, key=lambda x: (x["objective_diff"], -x["latency_p50_s"]))
        if best["latency_p95_s"] > 5 and best["verdict"] != "REJECT":
            best["verdict"] = "OWNER_DECISION (latency)"
        out = {"grid": res, "chosen": best, "decision": best["verdict"]}
        (IMP / "rr_dev.json").write_text(json.dumps(out, indent=1), "utf-8")
        print(json.dumps({k: best[k] for k in ("model", "alpha", "objective_diff", "ci95", "r10_change", "latency_p50_s", "latency_p95_s", "verdict")}, indent=1))
    elif a.mode == "combo":
        cp = json.loads((IMP / "cfg_dev.json").read_text("utf-8"))["chosen"]
        rp = json.loads((IMP / "rr_dev.json").read_text("utf-8"))["chosen"]
        sc, _ = rr_load("dev", rp["model"])
        both = Plus(lam=cp["lam"], mu=cp["mu"], alpha=rp["alpha"])
        single = Plus(lam=cp["lam"], mu=cp["mu"]) if cp["objective_diff"] >= rp["objective_diff"] else Plus(alpha=rp["alpha"])
        d = decide(metrics(g, F, Rl, dev, both, sc), metrics(g, F, Rl, dev, single, sc))
        (IMP / "combo_dev.json").write_text(json.dumps({"both": both.label(), "vs": single.label(), **d}, indent=1), "utf-8")
        print(json.dumps({"vs": single.label(), **{k: d[k] for k in ("objective_diff", "ci95", "verdict")}}, indent=1))
    elif a.mode == "test":
        cases = ids(g, "test")
        arms = {"baseline": (Plus(), None)}
        cp = json.loads((IMP / "cfg_dev.json").read_text("utf-8"))["chosen"]
        arms["cfg"] = (Plus(lam=cp["lam"], mu=cp["mu"]), None)
        rp_path = IMP / "rr_dev.json"
        if rp_path.exists():
            rp = json.loads(rp_path.read_text("utf-8"))["chosen"]
            sc, lat = rr_load("test", rp["model"])
            arms["rr"] = (Plus(alpha=rp["alpha"]), sc)
            if (IMP / "combo_dev.json").exists():
                arms["cfg+rr"] = (Plus(lam=cp["lam"], mu=cp["mu"], alpha=rp["alpha"]), sc)
        M = {n: metrics(g, F, Rl, cases, p, s) for n, (p, s) in arms.items()}
        rep = {"n_cases": len(cases), "arms": {n: p.label() for n, (p, _) in arms.items()}, "results": {}}
        for n, m in M.items():
            for cd in "AB":
                r = {k: mean_by(m, cd, k) for k in ("r1", "r5", "r10", "mrr", "ndcg")}
                if n != "baseline":
                    for k in ("r1", "r10", "mrr"):
                        diffs = [m[(c, cd)][k] - M["baseline"][(c, cd)][k] for c in cases]
                        mean, lo, hi = boot(diffs)
                        r[f"{k}_diff"] = {"mean": mean, "ci95": [lo, hi], "sign_p": sign_p(diffs)}
                    r["regressions_r10"] = [c for c in cases if M["baseline"][(c, cd)]["r10"] > m[(c, cd)]["r10"]]
                    r["gains_r10"] = [c for c in cases if M["baseline"][(c, cd)]["r10"] < m[(c, cd)]["r10"]]
                rep["results"][f"{n}|{cd}"] = r
            if n != "baseline":
                for cd in "AB":
                    with open(IMP / f"test_{n}_{cd}.jsonl", "w", encoding="utf-8", newline="\n") as fh:
                        for c in cases:
                            fh.write(json.dumps({"case_id": c, "method": f"hybrid_{n}", "condition": cd, "ranked": m[(c, cd)]["ranked"]}) + "\n")
        (IMP / "test_report.json").write_text(json.dumps(rep, indent=1), "utf-8")
        print(json.dumps(rep["results"], indent=1)[:6000])
    else:
        sys.exit("unknown mode")


main()
