# ruff: noqa: E501
"""Run the three independent TF-A4 retrieval baselines (BM25-only, embedding-only, graph-only)
under evidence conditions A and B (ADR 0004 §4.1a; docs/plans/a4-retrieval-protocol.md). Local only,
no LLM. One faulty tree per case (pristine lab + mutation.patch, evidence access applied), shared by
all methods and both conditions. Resumable: a case already in the output file is skipped.

Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_run_baselines.py --version v1 [--shard i/n]
Output: results/a4_retrieval/<version>/runs/<method>_<cond>.shard<i>.jsonl + run_record.json
"""

import argparse
import json
import os
import platform
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

os.environ.setdefault("TF_RETNEXT_PRIMARY", "jina")

import hashlib

from traceforge.agent import symptom as sm
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.retrieval_bench.types import QueryText
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.retrieval.lexical import index_for, tokenize
from traceforge.retrieval_bench import methods  # noqa: F401  (registers RET-GRAPH)
from traceforge.retrieval_bench.a4_gold import apply_evidence_access
from traceforge.retrieval_bench.registry import get
from traceforge.retrieval_bench.repo_ctx import build_context
from traceforge.retrieval_next import bench_plugin  # noqa: F401  (registers RET-SEM)

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
K = 10


def bm25_only(ctx, text: str, k: int) -> tuple[list[str], list[float]]:
    """Plain BM25Okapi over the corpus chunks (identifier-aware tokenizer); no anchors, no graph."""
    idx = index_for(ctx.corpus)
    raw = idx.scores(tokenize(text))
    ranked = sorted(((s, c.hit_id) for c, s in zip(idx.chunks, raw, strict=True) if c.kind != "test" and s > 0), key=lambda x: (-x[0], x[1]))
    out, scores = [], []
    for s, h in ranked:
        if h not in out:
            out.append(h)
            scores.append(round(s, 6))
        if len(out) == k:
            break
    return out, scores


def structured(case, cond: str, sym: dict) -> EvidenceBundle:
    """The same information as the condition's query text, in the product's evidence form (the
    graph method reads anchors from structured items, not from free text): incident (issue), logs
    (+ stack trace in A) as a log item, and in A the captured failing-test record (no findings)."""
    def item(n, kind, text):
        return EvidenceItem(id=f"EV-{n:04d}", kind=kind, service=case.service, content=text,
                            sha256=hashlib.sha256(text.encode()).hexdigest())  # fmt: skip

    items = [item(1, "issue", case.incident_text)]
    log = "\n".join(x for x in (case.logs, case.stack_trace if cond == "A" else "") if x.strip())
    if log:
        items.append(item(2, "log", log))
    ev = EvidenceBundle(incident_id=case.case_id, base_sha="0" * 40, compose_sha256="0" * 64, items=items)
    if cond == "A" and sym.get("items"):
        s = sm.Symptom(status=sym["status"], items=[sm.SymptomItem(**i) for i in sym["items"]],
                       counts=sym.get("counts", {}), sources=sym.get("sources", {}), truncated=sym.get("truncated", False))  # fmt: skip
        ev = sm.with_symptom(ev, s, findings=False)
    return ev


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--shard", default="0/1")
    a = ap.parse_args()
    i, n = map(int, a.shard.split("/"))
    qdir = DS / "tf-a4/retrieval" / ("" if a.version == "v1" else a.version)
    queries = {}
    for cond in ("A", "B"):
        for r in map(json.loads, open(qdir / f"queries_{cond}.jsonl", encoding="utf-8")):
            queries.setdefault(r["case_id"], {})[cond] = r
    out = ROOT / "results/a4_retrieval" / a.version / "runs"
    out.mkdir(parents=True, exist_ok=True)
    files = {(m, c): out / f"{m}_{c}.shard{i}.jsonl" for m in ("bm25", "embedding", "graph") for c in ("A", "B")}
    done = set()
    for f in files.values():
        if f.exists():
            done |= {json.loads(x)["case_id"] for x in open(f, encoding="utf-8")}
    sem, graph = get("RET-SEM"), get("RET-GRAPH")
    ids = sorted(queries)[i::n]
    head = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, cwd=ROOT).stdout.strip()
    rec = {"version": a.version, "shard": a.shard, "commit": head, "k": K, "machine": platform.node(),
           "methods": {"bm25": "rank_bm25.BM25Okapi, retrieval.lexical.tokenize, test chunks excluded",
                       "embedding": "RET-SEM (retrieval_next DenseRetriever, jina-embeddings-v2-base-code via Ollama)",
                       "graph": "RET-GRAPH (retrieval.pure_graph); anchors from the condition's evidence in structured form (same content as the query text)"},
           "started": time.strftime("%Y-%m-%dT%H:%M:%S"), "cases": len(ids)}
    for cid in ids:
        if cid in done:
            continue
        case = TfA4Case.model_validate_json((DS / "cases" / cid / "case.json").read_bytes())
        work = Path(tempfile.mkdtemp(prefix="tf-a4b-"))
        try:
            p = DS / "cases" / cid / "mutation.patch"
            tree = materialize(p.read_text("utf-8") if p.is_file() else "", work / "t", ROOT / "lab", case.service)
            apply_evidence_access(case, tree)
            ctx = build_context(cid, tree)
            rows = {}
            for cond in ("A", "B"):
                text = queries[cid][cond]["query"]
                q = ctx.make_query(cid, text, case.service)
                sym = json.loads((DS / "tf-a4/retrieval/symptoms" / f"{cid}.json").read_text("utf-8"))
                qg = QueryText(text, cid, structured(case, cond, sym), case.service)
                t = time.perf_counter(); r, s = bm25_only(ctx, text, K); dt = time.perf_counter() - t
                rows[("bm25", cond)] = {"ranked": r, "scores": s, "latency_s": round(dt, 4)}
                t = time.perf_counter(); r = sem(ctx, q, K); dt = time.perf_counter() - t
                rows[("embedding", cond)] = {"ranked": r, "scores": None, "latency_s": round(dt, 4)}
                t = time.perf_counter(); r = graph(ctx, qg, K); dt = time.perf_counter() - t
                rows[("graph", cond)] = {"ranked": r, "scores": None, "latency_s": round(dt, 4)}
            for (m, c), row in rows.items():
                with open(files[(m, c)], "a", encoding="utf-8", newline="\n") as fh:
                    fh.write(json.dumps({"case_id": cid, "method": m, "condition": c, **row}) + "\n")
            print(cid, "ok", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    rec["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    (out / f"run_record.shard{i}.json").write_text(json.dumps(rec, indent=1), "utf-8")


main()
