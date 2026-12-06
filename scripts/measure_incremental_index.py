# ruff: noqa: E501
"""Measure incremental re-indexing on a scratch copy of the lab repo (local only, no model API).

Steps, each timed, on a copy of lab/ in a temporary directory:
  1. code graph, cold (every file parsed) and warm (per-file facts cache, content-hash validated);
  2. embedding index (jina-embeddings-v2-base-code via local Ollama), cold sync and warm resync;
  3. edit one function body, rename one function, delete one file; after each, rebuild the graph
     (count re-parsed files) and resync the index (count NEW/MODIFIED/DELETED/MOVED and texts
     embedded), then verify the live index against the corpus (index.verify).
Output: results/d4/incremental_index.json. Requires Ollama with the jina model pulled.
  backend/.venv/Scripts/python.exe scripts/measure_incremental_index.py
"""

from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from traceforge.codeintel import build_graph  # noqa: E402
from traceforge.index import EmbeddingIndex  # noqa: E402
from traceforge.index.search import verify  # noqa: E402
from traceforge.retrieval.corpus import get_corpus  # noqa: E402
from traceforge.retrieval_next.dense import MODELS, PrefixedOllamaEmbedder  # noqa: E402

EDIT_FILE = "lab/shop_api/app/coupons.py"
DELETE_FILE = "lab/billing/money.py"


def step(name, repo, cache, idx, out):
    t0 = time.perf_counter()
    g = build_graph(repo, base_sha="measure", cache_dir=cache)
    tg = time.perf_counter() - t0
    corpus = get_corpus(g)
    t1 = time.perf_counter()
    rep = idx.sync(corpus.chunks, g, f"measure-{name}")
    ts = time.perf_counter() - t1
    problems = verify(idx, corpus.chunks)
    out.append({"step": name, "graph": {k: (round(v, 3) if isinstance(v, float) else v) for k, v in g.stats.items()},
                "graph_build_s": round(tg, 3), "chunks": len(corpus.chunks),
                "index_sync": rep.as_dict(), "index_sync_s": round(ts, 3), "verify_problems": len(problems)})  # fmt: skip
    print(name, out[-1]["graph"]["reparsed"], rep.as_dict())


def main() -> None:
    tmp = Path(tempfile.mkdtemp(prefix="tf-incr-"))
    try:
        repo = tmp / "repo"
        shutil.copytree(ROOT / "lab", repo / "lab", ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
        cache, emb = tmp / "facts", tmp / "embed"
        idx = EmbeddingIndex(emb, PrefixedOllamaEmbedder(MODELS["jina"]), 32)
        out: list[dict] = []
        step("cold", repo, cache, idx, out)
        step("warm (no change)", repo, cache, idx, out)
        f = repo / EDIT_FILE
        src = f.read_text(encoding="utf-8")
        f.write_text(src.replace("def discount_pct(", "def discount_pct(  # edited\n", 1) if "def discount_pct(" in src else src + "\n# edited\n", encoding="utf-8")
        step(f"edit one function body ({EDIT_FILE})", repo, cache, idx, out)
        src = f.read_text(encoding="utf-8")
        f.write_text(src.replace("def discount_pct(", "def discount_percent(", 1), encoding="utf-8")
        step(f"rename one function ({EDIT_FILE})", repo, cache, idx, out)
        (repo / DELETE_FILE).unlink()
        step(f"delete one file ({DELETE_FILE})", repo, cache, idx, out)
        res = {"embedding_model": MODELS["jina"].model, "repo": "lab/ (copy)", "steps": out,
               "note": "Measured once on this machine; timings vary. The live product path builds the graph with cache_dir=None (retrieval/sources.py), i.e. without the facts cache; the embedding index is incremental in the live path."}  # fmt: skip
        dest = ROOT / "results/d4/incremental_index.json"
        dest.write_text(json.dumps(res, indent=1), encoding="utf-8")
        print("wrote", dest)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
