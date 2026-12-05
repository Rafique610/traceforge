"""Score reranker pairs with a local cross-encoder (fastembed ONNX, CPU). Isolated venv:
runs/rerank-venv (fastembed only; the product venv is unchanged).

  runs/rerank-venv/Scripts/python.exe scripts/tfa4_rerank_score.py --split dev --model <id>
Input  results/a4_retrieval/v1.1/improvements/pairs_<split>.json
Output results/a4_retrieval/v1.1/improvements/rr_scores_<split>_<model short>.json
       {"model", "scores": {case: {cond: {hit: score}}}, "latency_s": [per query seconds]}
"""

import argparse
import json
import time
from pathlib import Path

from fastembed.rerank.cross_encoder import TextCrossEncoder

IMP = Path(__file__).resolve().parents[1] / "results/a4_retrieval/v1.1/improvements"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev")
    ap.add_argument("--model", required=True)
    a = ap.parse_args()
    pairs = json.loads((IMP / f"pairs_{a.split}.json").read_text("utf-8"))
    enc = TextCrossEncoder(model_name=a.model)
    list(enc.rerank("warm up", ["def f(): pass"]))
    scores, lat = {}, []
    for cid in sorted(pairs):
        for cond, q in pairs[cid].items():
            hits = sorted(q["docs"])
            t = time.perf_counter()
            s = list(enc.rerank(q["query"], [q["docs"][h] for h in hits], batch_size=16))
            lat.append(time.perf_counter() - t)
            scores.setdefault(cid, {})[cond] = {h: float(v) for h, v in zip(hits, s, strict=True)}
        print(cid, flush=True)
    out = IMP / f"rr_scores_{a.split}_{a.model.split('/')[-1]}.json"
    out.write_text(json.dumps({"model": a.model, "scores": scores, "latency_s": lat}), "utf-8")


main()
