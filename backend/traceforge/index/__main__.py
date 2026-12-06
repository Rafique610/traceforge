# ruff: noqa: E501
"""CLI: python -m traceforge.index {sync,verify,gc,watch} --repo R --namespace-root D [--model M] [--fake]

`watch` is the re-index trigger: it polls a cheap fingerprint of the repository (git HEAD plus
`git status --porcelain`, or file sizes and mtimes outside git) every --interval seconds and runs
an incremental `sync` only when the fingerprint changed. Polling, not an OS file watcher, so it
behaves the same on every platform; the graph build reuses the per-file facts cache under
<namespace-root>/facts, so an unchanged file is never re-parsed."""

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from traceforge.codeintel import build_graph
from traceforge.retrieval.corpus import build_corpus

from . import EmbeddingIndex, FakeEmbedder, OllamaEmbedder, verify


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="traceforge.index")
    ap.add_argument("cmd", choices=["sync", "verify", "gc", "watch"])
    ap.add_argument("--repo", required=True)
    ap.add_argument("--namespace-root", required=True)
    ap.add_argument("--model", default="all-minilm:22m")
    ap.add_argument("--commit", default=None)
    ap.add_argument("--fake", action="store_true", help="offline FakeEmbedder (testing)")
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--interval", type=float, default=5.0, help="watch: seconds between polls")
    ap.add_argument("--max-cycles", type=int, default=0, help="watch: stop after N polls (0 = run)")
    a = ap.parse_args(argv)
    if a.cmd == "watch":
        return watch(a)
    t0 = time.perf_counter()
    graph = build_graph(Path(a.repo), cache_dir=None)
    chunks = build_corpus(graph).chunks
    t_graph = time.perf_counter() - t0
    emb = FakeEmbedder(dims=384) if a.fake else OllamaEmbedder(a.model, batch_size=a.batch_size)
    idx = EmbeddingIndex(a.namespace_root, emb, a.batch_size)
    if a.cmd == "sync":
        rep = idx.sync(chunks, graph, a.commit or graph.base_sha)
        print(
            json.dumps(
                {
                    **rep.as_dict(),
                    "chunks": len(chunks),
                    "graph_corpus_seconds": round(t_graph, 3),
                    "storage_bytes": idx.store.storage_bytes(),
                    "namespace": str(idx.store.dir),
                },
                indent=1,
            )
        )
        return 0
    if a.cmd == "gc":
        print(json.dumps({"removed": idx.gc("active")}))
        return 0
    problems = verify(idx, chunks, graph)
    print(json.dumps({"ok": not problems, "problems": problems}, indent=1))
    return 1 if problems else 0


_SKIP = {".git", "__pycache__", ".venv", "node_modules", ".pytest_cache"}


def fingerprint(repo: Path) -> str:
    """Changes whenever a tracked or untracked file changes; cheap (no file contents read)."""
    try:
        head = subprocess.run(
            ["git", "-C", str(repo), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        dirty = subprocess.run(
            ["git", "-C", str(repo), "status", "--porcelain", "-uall"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        # porcelain lists a modified file once, so a second edit of the same file needs its stat too
        stats = "".join(_stat(repo / ln[3:].strip().strip('"')) for ln in dirty.splitlines())
        return hashlib.sha256((head + dirty + stats).encode()).hexdigest()
    except (OSError, subprocess.CalledProcessError):
        files = sorted(
            p for p in repo.rglob("*") if p.is_file() and not _SKIP & set(p.relative_to(repo).parts)
        )
        return hashlib.sha256(
            "".join(f"{p.relative_to(repo).as_posix()}{_stat(p)}" for p in files).encode()
        ).hexdigest()


def _stat(p: Path) -> str:
    try:
        st = p.stat()
        return f":{st.st_size}:{st.st_mtime_ns};"
    except OSError:
        return ":gone;"


def watch(a) -> int:
    repo, last, cycles = Path(a.repo), None, 0
    emb = FakeEmbedder(dims=384) if a.fake else OllamaEmbedder(a.model, batch_size=a.batch_size)
    idx = EmbeddingIndex(a.namespace_root, emb, a.batch_size)
    facts = Path(a.namespace_root) / "facts"
    while True:
        fp = fingerprint(repo)
        if fp != last:
            t0 = time.perf_counter()
            graph = build_graph(repo, cache_dir=facts)
            rep = idx.sync(build_corpus(graph).chunks, graph, a.commit or graph.base_sha)
            print(
                json.dumps(
                    {
                        **rep.as_dict(),
                        "reparsed": graph.stats.get("reparsed"),
                        "total_seconds": round(time.perf_counter() - t0, 3),
                    }
                ),
                flush=True,
            )
            last = fp
        cycles += 1
        if a.max_cycles and cycles >= a.max_cycles:
            return 0
        time.sleep(a.interval)


if __name__ == "__main__":
    sys.exit(main())
