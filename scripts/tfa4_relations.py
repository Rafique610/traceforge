# ruff: noqa: E501
"""Cache, per case, what the hybrid-improvement arms need beyond hybrid_features/ (no re-embedding):
  texts:   hit id -> "{kind} {name}\\n{chunk text}" (first 2000 chars) for every cached candidate
  readers: config hit id -> sorted hit ids of the symbols that read it (graph reads_config in-edges)
Same faulty tree as the baselines (pristine lab + mutation.patch, evidence access applied).
Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_relations.py [--shard i/n]
Output: results/a4_retrieval/v1.1/improvements/relations/<case>.json (resumable)
"""

import argparse
import json
import shutil
import tempfile
from pathlib import Path

from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.retrieval_bench.a4_gold import apply_evidence_access
from traceforge.retrieval_bench.repo_ctx import build_context

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
RES = ROOT / "results/a4_retrieval/v1.1"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--shard", default="0/1")
    i, n = map(int, ap.parse_args().shard.split("/"))
    out = RES / "improvements/relations"
    out.mkdir(parents=True, exist_ok=True)
    ids = sorted(p.stem for p in (RES / "hybrid_features").glob("*.json"))
    for cid in ids[i::n]:
        f = out / f"{cid}.json"
        if f.exists():
            continue
        feats = json.loads((RES / "hybrid_features" / f"{cid}.json").read_text("utf-8"))
        cands = set(feats["conds"]["A"]["cands"]) | set(feats["conds"]["B"]["cands"])
        case = TfA4Case.model_validate_json((DS / "cases" / cid / "case.json").read_bytes())
        work = Path(tempfile.mkdtemp(prefix="tf-a4r-"))
        try:
            p = DS / "cases" / cid / "mutation.patch"
            tree = materialize(p.read_text("utf-8") if p.is_file() else "", work / "t", ROOT / "lab", case.service)
            apply_evidence_access(case, tree)
            ctx = build_context(cid, tree)
            g, corpus = ctx.graph, ctx.corpus
            texts, readers = {}, {}
            for h in sorted(cands):
                c = corpus.by_hit.get(h)
                if c is None:
                    continue
                texts[h] = f"{c.kind} {c.name}\n{c.text}"[:2000]
                if c.kind == "config_key" and c.node_id in g.nx:
                    rs = set()
                    for u, _v, d in g.nx.in_edges(c.node_id, data=True):
                        if d["type"] != "reads_config":
                            continue
                        rc = corpus.by_node.get(u)
                        if rc is not None and rc.kind != "test":
                            rs.add(rc.hit_id)
                    readers[h] = sorted(rs)
            f.write_text(json.dumps({"case_id": cid, "texts": texts, "readers": readers}), "utf-8")
            print(cid, "ok", flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)


main()
