# ruff: noqa: E501
"""Stage-1 of the final hybrid evaluation: per case and condition, extract every per-candidate signal
the hybrid (backend/traceforge/retrieval_next/final.py) combines, once, so the dev-only tuning and the
BM25 ablation are pure offline re-scoring (no re-indexing, no LLM). Local only.

Signals per candidate hit (pools: dense top-100, BM25 top-100, every graph-reached hit):
  cos   - dense cosine of the semantic text (incident + logs; never the test output, see ANALYSIS.md)
  bm25  - BM25Okapi score of the condition's full query text
  gs    - graph score from the evidence's structured anchors (pure_graph, as RET-GRAPH)
  ga    - graph score from semantic anchors (top-SEM_ANCHORS dense hits, strength = cosine)
plus per query: anchor counts, access-refused paths, max cosine.

Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_hybrid_features.py --version v1.1 [--shard i/n]
Output: results/a4_retrieval/<version>/hybrid_features/<case>.json (resumable)
"""

import argparse
import hashlib
import json
import os
import shutil
import tempfile
import time
from pathlib import Path

os.environ.setdefault("TF_RETNEXT_PRIMARY", "jina")

from traceforge.agent import symptom as sm
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.retrieval.lexical import index_for, tokenize
from traceforge.retrieval.pure_graph import anchors_of, walk
from traceforge.retrieval_bench.a4_gold import ACCESS_FILE, apply_evidence_access
from traceforge.retrieval_bench.registry import get
from traceforge.retrieval_bench.repo_ctx import build_context
from traceforge.retrieval_next import bench_plugin  # noqa: F401  (registers RET-SEM)

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
POOL = 100
SEM_ANCHORS = 10
SEM_HOPS = 2


def structured(case, cond: str, sym: dict) -> EvidenceBundle:
    """Same as tfa4_run_baselines.structured (kept identical)."""

    def item(n, kind, text):
        return EvidenceItem(id=f"EV-{n:04d}", kind=kind, service=case.service, content=text,
                            sha256=hashlib.sha256(text.encode()).hexdigest())  # fmt: skip

    items = [item(1, "issue", case.incident_text)]
    log = "\n".join(x for x in (case.logs, case.stack_trace if cond == "A" else "") if x.strip())
    if log:
        items.append(item(2, "log", log))
    ev = EvidenceBundle(
        incident_id=case.case_id, base_sha="0" * 40, compose_sha256="0" * 64, items=items
    )
    if cond == "A" and sym.get("items"):
        s = sm.Symptom(status=sym["status"], items=[sm.SymptomItem(**i) for i in sym["items"]],
                       counts=sym.get("counts", {}), sources=sym.get("sources", {}), truncated=sym.get("truncated", False))  # fmt: skip
        ev = sm.with_symptom(ev, s, findings=False)
    return ev


def graph_scores(ctx, anchors) -> dict[str, list[float]]:
    """hit -> [score, anchors reaching, min hops] (pure_graph scoring rule)."""
    out: dict[str, list[float]] = {}
    for node, strength, hops in anchors:
        for nid, (cost, h) in walk(ctx.graph, node, hops).items():
            c = ctx.corpus.by_node.get(nid)
            if c is None or c.kind == "test":
                continue
            r = out.setdefault(c.hit_id, [0.0, 0, 99])
            r[0] += strength / (1.0 + cost)
            r[1] += 1
            r[2] = min(r[2], h)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1.1")
    ap.add_argument("--shard", default="0/1")
    ap.add_argument(
        "--out-name",
        default="hybrid_features",
        help="output folder under results/a4_retrieval/<version>/",
    )
    ap.add_argument(
        "--service", help="only cases of this service (e.g. billing for the TOML replay)"
    )
    a = ap.parse_args()
    i, n = map(int, a.shard.split("/"))
    qdir = DS / "tf-a4/retrieval" / ("" if a.version == "v1" else a.version)
    queries: dict = {}
    for cond in ("A", "B"):
        for r in map(json.loads, open(qdir / f"queries_{cond}.jsonl", encoding="utf-8")):
            queries.setdefault(r["case_id"], {})[cond] = r["query"]
    out = ROOT / "results/a4_retrieval" / a.version / a.out_name
    out.mkdir(parents=True, exist_ok=True)
    sem = get("RET-SEM")
    for cid in sorted(queries)[i::n]:
        f = out / f"{cid}.json"
        if f.exists():
            continue
        case = TfA4Case.model_validate_json((DS / "cases" / cid / "case.json").read_bytes())
        if a.service and case.service != a.service:
            continue
        work = Path(tempfile.mkdtemp(prefix="tf-a4h-"))
        try:
            p = DS / "cases" / cid / "mutation.patch"
            tree = materialize(
                p.read_text("utf-8") if p.is_file() else "", work / "t", ROOT / "lab", case.service
            )
            apply_evidence_access(case, tree)
            acc = tree / ACCESS_FILE
            refused = json.loads(acc.read_text("utf-8")) if acc.is_file() else None
            ctx = build_context(cid, tree)
            idx = index_for(ctx.corpus)
            sym = json.loads((DS / "tf-a4/retrieval/symptoms" / f"{cid}.json").read_text("utf-8"))
            rec = {"case_id": cid, "service": case.service, "access": refused, "conds": {}}
            t0 = time.perf_counter()
            sem_text = queries[cid]["B"]  # incident + logs: the semantic channel in both conditions
            dense = [
                (h.id, float(h.score))
                for h in sem.scores(ctx, ctx.make_query(cid, sem_text, case.service), POOL)
            ]
            dense_seen: dict[str, float] = {}
            for h, s in dense:
                dense_seen.setdefault(h, s)
            t_dense = time.perf_counter() - t0
            sem_anchors = []
            for h, s in list(dense_seen.items())[:SEM_ANCHORS]:
                c = ctx.corpus.by_hit.get(h)
                node = c and (c.node_id if c.node_id in ctx.graph.nx else c.parent)
                if node and node in ctx.graph.nx:
                    sem_anchors.append((node, max(s, 0.0), SEM_HOPS))
            ga = graph_scores(ctx, sem_anchors)
            for cond in ("A", "B"):
                t1 = time.perf_counter()
                raw = idx.scores(tokenize(queries[cid][cond]))
                bm = {}
                for c, s in sorted(
                    zip(idx.chunks, raw, strict=True), key=lambda x: (-x[1], x[0].hit_id)
                ):
                    if c.kind != "test" and s > 0 and c.hit_id not in bm:
                        bm[c.hit_id] = float(s)
                    if len(bm) == POOL:
                        break
                t_bm = time.perf_counter() - t1
                t2 = time.perf_counter()
                anc = anchors_of(structured(case, cond, sym), ctx.graph, case.service)
                gs = graph_scores(ctx, [(x.node_id, x.strength, 3) for x in anc])
                t_g = time.perf_counter() - t2
                cands = set(dense_seen) | set(bm) | set(gs) | set(ga)
                rows = {}
                for h in cands:
                    c = ctx.corpus.by_hit.get(h)
                    rows[h] = {"path": c.path if c else "", "kind": c.kind if c else "",
                               "cos": dense_seen.get(h), "bm25": bm.get(h),
                               "gs": gs.get(h), "ga": ga.get(h)}  # fmt: skip
                rec["conds"][cond] = {"n_struct_anchors": len(anc),
                                      "anchor_sources": sorted({x.source for x in anc}),
                                      "max_cos": dense[0][1] if dense else 0.0,
                                      "latency_s": {"dense": round(t_dense, 4), "bm25": round(t_bm, 4), "graph": round(t_g, 4)},
                                      "cands": rows}  # fmt: skip
            f.write_text(json.dumps(rec), "utf-8")
            print(cid, "ok", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)


main()
