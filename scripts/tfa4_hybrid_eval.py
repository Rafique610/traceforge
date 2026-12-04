# ruff: noqa: E501
"""Stage-2 of the final hybrid evaluation (offline over hybrid_features/, no re-indexing):

1. Tune the ranking weights on the 16 ordinary DEV cases only (both conditions, objective =
   mean of Recall@10 and MRR over A and B). Grid fixed below, chosen before looking at test.
2. BM25-inside-hybrid ablation on DEV only: best config without BM25 vs best with BM25; paired
   bootstrap CI on per-case (R@10 + MRR)/2; decision rule of docs/plans/a4-retrieval-protocol.md.
3. Freeze the chosen config to results/a4_retrieval/<version>/hybrid_config.json, then write the
   hybrid run files for every case (dev + test) and the abstention decisions.

Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_hybrid_eval.py --version v1.1
"""

import argparse
import itertools
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from traceforge.retrieval_bench.a4_score import score_case
from traceforge.retrieval_next.final import Config, decide, rank

ROOT = Path(__file__).resolve().parents[1]
DS = ROOT / "datasets"


def norm(i: str) -> str:
    if i.startswith("cfg:") and "." in i.split(":", 1)[1]:
        return "cfg:" + i.split(".", 1)[1]
    return i


def file_of(i: str) -> str | None:
    return i.split(":", 1)[1].split("::")[0] if i.startswith(("sym:", "test:")) else i


def per_case(cfg, feats, gold, ids):
    out = {}
    for cid in ids:
        for cond in ("A", "B"):
            r, s = rank(feats[cid]["conds"][cond], feats[cid]["service"], cfg)
            m = score_case([norm(x) for x in r], set(gold[cid]), file_of, scores=s)
            out[(cid, cond)] = (m["recall_any@10"] + m["mrr"]) / 2
    return out


def grid(with_bm25: bool):
    for wc, wg, wa, wf, nf, off in itertools.product((0.5, 1.0), (0.5, 1.0, 2.0), (0.0, 0.25, 0.5, 1.0),
                                                     (0.0, 0.3), (10, 20, 1000), (0.0, 0.2)):  # fmt: skip
        for wb in ((0.25, 0.5, 1.0) if with_bm25 else (0.0,)):
            yield Config(w={"cos": wc, "gs": wg, "ga": wa, "bm25": wb}, w_file=wf, files=nf, off_service=off)


def best(feats, gold, dev, with_bm25):
    top = None
    for cfg in grid(with_bm25):
        pc = per_case(cfg, feats, gold, dev)
        v = sum(pc.values()) / len(pc)
        if top is None or v > top[0] + 1e-12:
            top = (v, cfg, pc)
    return top


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1.1")
    a = ap.parse_args()
    qdir = DS / "tf-a4/retrieval" / ("" if a.version == "v1" else a.version)
    res = ROOT / "results/a4_retrieval" / a.version
    g = {r["case_id"]: r for r in map(json.loads, open(qdir / "gold.jsonl", encoding="utf-8"))}
    feats = {cid: json.loads((ROOT / "results/a4_retrieval/v1.1/hybrid_features" / f"{cid}.json").read_text("utf-8")) for cid in g}
    gold = {cid: [norm(x) for x in r["gold"]] for cid, r in g.items()}
    dev = sorted(c for c, r in g.items() if r["split"] == "dev" and r["category"] == "ordinary_retrieval")

    nb, wb = best(feats, gold, dev, False), best(feats, gold, dev, True)
    keys = sorted(nb[2])
    rng = random.Random(4009)
    diffs = [wb[2][k] - nb[2][k] for k in keys]
    boots = sorted(sum(diffs[rng.randrange(len(diffs))] for _ in diffs) / len(diffs) for _ in range(2000))
    lo, hi = boots[50], boots[1949]
    mean = sum(diffs) / len(diffs)
    if lo > 0:
        choice, why = wb, "BM25 helps on dev with a paired CI above zero: keep BM25"
    else:
        choice, why = nb, "no dev gain with a paired CI above zero: drop BM25 (simpler architecture)"
    ablation = {"split": "dev (16 ordinary cases x conditions A, B)", "objective": "(R@10 + MRR) / 2",
                "without_bm25": {"objective": nb[0], "config": nb[1].label()},
                "with_bm25": {"objective": wb[0], "config": wb[1].label()},
                "paired_diff_with_minus_without": {"mean": mean, "ci95": [lo, hi]},
                "decision": why}  # fmt: skip
    cfg = choice[1]
    (res / "hybrid_config.json").write_text(json.dumps({"config": cfg.label(), "w": cfg.w, "w_file": cfg.w_file,
        "files": cfg.files, "off_service": cfg.off_service, "tau": cfg.tau, "bm25_ablation": ablation}, indent=1), "utf-8")  # fmt: skip
    print(json.dumps(ablation, indent=1))

    runs = res / "runs"
    abst = []
    for cond in ("A", "B"):
        with open(runs / f"hybrid_{cond}.jsonl", "w", encoding="utf-8", newline="\n") as fh:
            for cid in sorted(g):
                f = feats[cid]
                r, s = rank(f["conds"][cond], f["service"], cfg)
                case = json.loads((DS / "cases" / cid / "case.json").read_text("utf-8"))
                logs = "\n".join([case.get("logs", "")] + ([case.get("stack_trace", "")] if cond == "A" else []))
                sym = json.loads((DS / "tf-a4/retrieval/symptoms" / f"{cid}.json").read_text("utf-8"))
                d = decide(f, cond, logs, len(sym.get("items", [])), cfg)
                lat = sum(f["conds"][cond]["latency_s"][x] for x in ("dense", "graph")) + (f["conds"][cond]["latency_s"]["bm25"] if cfg.w.get("bm25") else 0)
                fh.write(json.dumps({"case_id": cid, "method": "hybrid", "condition": cond, "ranked": r, "scores": s,
                                     "latency_s": round(lat, 4), "decision": d.action, "reason": d.reason, "paths": list(d.paths)}) + "\n")  # fmt: skip
                abst.append({"case_id": cid, "split": g[cid]["split"], "category": g[cid]["category"], "condition": cond,
                             "decision": d.action, "paths": list(d.paths), "gold": g[cid]["gold"]})  # fmt: skip
    (res / "hybrid_decisions.json").write_text(json.dumps(abst, indent=1), "utf-8")
    summary = {}
    for cond in ("A", "B"):
        for cat in sorted({x["category"] for x in abst}):
            rows = [x for x in abst if x["condition"] == cond and x["category"] == cat and x["split"] == "test"]
            if rows:
                summary[f"{cond}|{cat}"] = {d: sum(x["decision"] == d for x in rows) for d in ("answer", "abstain", "request_access", "runtime_dependency")}
    expected = {"ordinary_retrieval": {"answer"}, "missing_evidence": {"abstain", "request_access"},
                "access_boundary": {"request_access"}, "control:runtime_dependency": {"runtime_dependency", "abstain"},
                "control:insufficient_evidence": {"abstain"}}  # fmt: skip
    metrics = {}
    for cond in ("A", "B"):
        rows = [x for x in abst if x["condition"] == cond and x["split"] == "test"]
        should = [x for x in rows if x["category"] != "ordinary_retrieval"]
        did = [x for x in rows if x["decision"] != "answer"]
        tp = [x for x in did if x["category"] != "ordinary_retrieval"]
        named = [x for x in rows if x["category"] == "access_boundary" and x["decision"] == "request_access" and x["paths"]]
        metrics[cond] = {"abstention_precision": len(tp) / len(did) if did else None,
                         "abstention_recall": len(tp) / len(should) if should else None,
                         "unsupported_answer_rate": sum(x["decision"] == "answer" for x in should) / len(should),
                         "correct_action_rate": sum(x["decision"] in expected[x["category"]] for x in should) / len(should),
                         "access_request_names_path": len(named) / max(1, sum(x["category"] == "access_boundary" for x in rows)),
                         "false_abstention_on_fault_cases": sum(x["decision"] != "answer" for x in rows if x["category"] == "ordinary_retrieval")}  # fmt: skip
    (res / "hybrid_abstention.json").write_text(json.dumps({"counts": summary, "metrics": metrics}, indent=1), "utf-8")
    print(json.dumps({"counts": summary, "metrics": metrics}, indent=1))


main()
