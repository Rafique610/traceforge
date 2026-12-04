# ruff: noqa: E501
"""Write the TF-A4 retrieval inputs (incident text only) and the scorer-side gold.

datasets/tf-a4/retrieval/queries.jsonl  -> what every retrieval method may read: case_id, service, query
datasets/tf-a4/retrieval/gold.jsonl     -> scorer only: corpus hit ids, category, dev-overlap flag
Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_retrieval_inputs.py
"""

import json
import tempfile
from pathlib import Path

from traceforge.codeintel import build_graph
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.retrieval.corpus import build_corpus
from traceforge.retrieval_bench.a4_gold import incident_query, resolve_gold

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
OUT = DS / "tf-a4" / "retrieval"
# final cases whose gold symbol is also a dev case's gold symbol (audit 5 Dec 2026): reported
# with and without, as a pre-registered sensitivity analysis
DEV_OVERLAP = {"tfa4-016", "tfa4-021", "tfa4-024", "tfa4-027", "tfa4-038", "tfa4-046", "tfa4-056",
               "tfa4-063", "tfa4-064", "tfa4-070", "tfa4-074", "tfa4-080", "tfa4-081", "tfa4-086"}  # fmt: skip


def main() -> None:
    tree = materialize("", Path(tempfile.mkdtemp()) / "t", ROOT / "lab", "billing")
    corpus = build_corpus(build_graph(tree, base_sha="inputs", cache_dir=None))
    manifest = json.loads((DS / "manifests" / "tf-a4-v1.json").read_text("utf-8"))
    ids = [m["case_id"] for m in manifest] + sorted(
        p.name for p in (DS / "cases").glob("tfa4-dev-*")
    )
    OUT.mkdir(parents=True, exist_ok=True)
    with (
        open(OUT / "queries.jsonl", "w", encoding="utf-8", newline="\n") as q,
        open(OUT / "gold.jsonl", "w", encoding="utf-8", newline="\n") as g,
    ):
        for cid in ids:
            c = TfA4Case.model_validate_json((DS / "cases" / cid / "case.json").read_bytes())
            q.write(json.dumps({"case_id": cid, "split": c.split, "service": c.service,
                                "query": incident_query(c)}) + "\n")  # fmt: skip
            fault = c.cause_class in ("configuration", "application_code")
            gold, missing = resolve_gold(c, corpus) if fault else (frozenset(), [])
            if missing:
                raise SystemExit(f"{cid}: unresolved gold {missing}")
            g.write(json.dumps({
                "case_id": cid, "split": c.split, "cause_class": c.cause_class,
                "category": "ordinary_retrieval" if fault else f"control:{c.cause_class}",
                "gold": sorted(gold), "dev_overlap": cid in DEV_OVERLAP,
            }) + "\n")  # fmt: skip
    print("wrote", len(ids), "cases to", OUT)


main()
