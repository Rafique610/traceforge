# ruff: noqa: E501
"""The evaluated final hybrid (retrieval_next/final.py) in the real investigate path.

Selected by TRACEFORGE_RETRIEVAL=hybrid (default: legacy, i.e. retrieval.retrieve L/G unchanged;
see agent.real_sources). Same signals as the A4 evaluation (scripts/tfa4_hybrid_features.py):

  cos : dense cosine (jina-embeddings-v2-base-code via Ollama, incremental content-addressed index)
        of the incident + logs text (issue and log evidence items; never the test output)
  gs  : pure_graph walks (3 hops) from the evidence anchors (frames, failing tests, routes, keys)
  ga  : pure_graph walks (2 hops) from the top SEM_ANCHORS dense hits (strength = cosine)
ranked by final.rank with the frozen A4 config (results/a4_retrieval/v1.1/hybrid_config.json),
then packed by the unchanged context_budget.pack. Every hit carries "hybrid:" reasons, so the run
record and the audit view show which retriever produced the context. ContextBundle.mode keeps the
condition's arm letter (the contract allows only L|G); the retriever is recorded in the reasons.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

from traceforge.contracts.context import ContextBundle
from traceforge.contracts.evidence import EvidenceBundle
from traceforge.retrieval.context_budget import Ranked, pack
from traceforge.retrieval.corpus import get_corpus, qualified_id
from traceforge.retrieval.pure_graph import anchors_of, walk
from traceforge.retrieval.sources import RealContextSource
from traceforge.retrieval_bench.repo_ctx import RepoContext, synth_evidence
from traceforge.retrieval_next.final import Config, rank

FROZEN = Config(
    w={"cos": 0.5, "gs": 0.5, "ga": 0.5, "bm25": 0.0}, w_file=0.0, files=10, off_service=0.2
)
POOL, SEM_ANCHORS, SEM_HOPS, EV_HOPS = 100, 10, 2, 3
SEM_KINDS = ("issue", "log")
INDEX_ROOT = Path(
    os.environ.get("TF_RETNEXT_INDEX_ROOT")
    or Path(__file__).resolve().parents[3] / "runs" / "bench_repos" / "embed_index"
)

_DENSE = None


def dense():
    global _DENSE
    if _DENSE is None:
        from traceforge.retrieval_next.dense import MODELS, DenseRetriever, PrefixedOllamaEmbedder

        _DENSE = DenseRetriever("jina", lambda: PrefixedOllamaEmbedder(MODELS["jina"]), INDEX_ROOT)
    return _DENSE


def semantic_text(evidence: EvidenceBundle) -> str:
    """Incident + logs: issue and log items, excluding the visible-test symptom items and the
    deterministic findings appended by agent.symptom.with_symptom (the evaluated hybrid embeds
    incident + logs only; test output dilutes the vector)."""
    keep = [i.content for i in evidence.items if i.kind in SEM_KINDS
            and not (i.origin or "").startswith("visible test run")
            and not i.content.startswith("FINDING")]  # fmt: skip
    return "\n".join(keep)[:8000]


def _graph_scores(graph, corpus, anchors) -> dict[str, list[float]]:
    out: dict[str, list[float]] = {}
    for node, strength, hops in anchors:
        for nid, (cost, h) in walk(graph, node, hops).items():
            c = corpus.by_node.get(nid)
            if c is None or c.kind == "test":
                continue
            r = out.setdefault(c.hit_id, [0.0, 0, 99])
            r[0] += strength / (1.0 + cost)
            r[1] += 1
            r[2] = min(r[2], h)
    return out


def hybrid_rank(
    evidence: EvidenceBundle,
    graph,
    repo: Path,
    service: str,
    cfg: Config = FROZEN,
    k: int = 40,
    semantic: str | None = None,
):
    """-> (ranked hit ids, scores, candidate signals, timings)."""
    corpus = get_corpus(graph)
    # one index namespace per repo tree: parallel investigations must not swap the same ACTIVE
    # pointer (found in the dev pilot: WinError 32 on ACTIVE.json under 6 parallel runs)
    ctx = RepoContext(f"live-{Path(repo).resolve().name}", Path(repo), graph, corpus)
    t0 = time.perf_counter()
    text = semantic if semantic is not None else semantic_text(evidence)
    hits = dense().scores(ctx, synth_evidence_query(evidence, text, service), POOL) if text else []
    cos: dict[str, float] = {}
    for h in hits:
        cos.setdefault(h.id, float(h.score))
    t1 = time.perf_counter()
    sem = []
    graph_on = graph_mode() == "on"
    for h, s in list(cos.items())[:SEM_ANCHORS] if graph_on and anchors_mode() == "on" else []:
        c = corpus.by_hit.get(h)
        node = c and (c.node_id if c.node_id in graph.nx else c.parent)
        if node and node in graph.nx:
            sem.append((node, max(s, 0.0), SEM_HOPS))
    ga = _graph_scores(graph, corpus, sem)
    anc = anchors_of(evidence, graph, service) if graph_on else []
    gs = _graph_scores(graph, corpus, [(a.node_id, a.strength, EV_HOPS) for a in anc])
    t2 = time.perf_counter()
    cands = {}
    for h in set(cos) | set(gs) | set(ga):
        c = corpus.by_hit.get(h)
        cands[h] = {"path": c.path if c else "", "kind": c.kind if c else "", "cos": cos.get(h),
                    "bm25": None, "gs": gs.get(h), "ga": ga.get(h)}  # fmt: skip
    order, scores = rank({"cands": cands}, service, cfg, k)
    timing = {"dense_s": round(t1 - t0, 4), "graph_s": round(t2 - t1, 4), "anchors": len(anc)}
    return order, scores, cands, corpus, timing


def anchors_mode() -> str:
    """Single-component ablation (D4, 5 Dec 2026): TRACEFORGE_HYBRID_ANCHORS=off removes Semantic Anchor
    Discovery only (no semantic-anchor walks, ga absent); evidence-anchor walks, dense score, hierarchy
    and ranking unchanged. Same as replay arm "- semantic anchor discovery (ga=0)". Default on."""
    return (
        "off"
        if os.environ.get("TRACEFORGE_HYBRID_ANCHORS", "on").strip().lower() == "off"
        else "on"
    )


def graph_mode() -> str:
    """Graph OFF ablation (owner design, 5 Dec 2026): TRACEFORGE_HYBRID_GRAPH=off disables
    Graph-Guided Retrieval only (no semantic-anchor or evidence-anchor walks: gs, ga absent), keeping
    the dense semantic signal and the hierarchical file cut. Same definition as the committed
    component ablation "graph OFF (cos only, hierarchy on)" (results/a4_retrieval/v1.1/
    hybrid_component_ablation.json; replay over hybrid_features reproduces R@10 0.623 / MRR 0.274).
    Never the shipped architecture; default is on."""
    return (
        "off" if os.environ.get("TRACEFORGE_HYBRID_GRAPH", "on").strip().lower() == "off" else "on"
    )


def synth_evidence_query(evidence: EvidenceBundle, text: str, service: str):
    from traceforge.retrieval_bench.types import QueryText

    return QueryText(
        text, evidence.incident_id, synth_evidence(evidence.incident_id, text, service), service
    )


class HybridContextSource(RealContextSource):
    """RealContextSource whose `retrieve` is the evaluated hybrid; tools (read_symbol, search) are
    inherited unchanged."""

    last_timing: dict | None = None

    def retrieve(
        self, evidence: EvidenceBundle, graph, mode: str, token_budget: int
    ) -> ContextBundle:
        g = self.graph
        service = next((i.service for i in evidence.items if i.service), "")
        try:
            order, scores, cands, corpus, timing = hybrid_rank(evidence, g, self.repo, service)
        except Exception as e:  # product-only degradation; evaluation runs never set the fallback
            if os.environ.get("TRACEFORGE_RETRIEVAL_FALLBACK", "").strip().lower() != "legacy":
                raise
            self.last_timing = {"fallback": "legacy", "error": type(e).__name__}
            return super().retrieve(evidence, graph, mode, token_budget)
        self.last_timing = timing
        ranked = []
        for h, s in zip(order, scores, strict=True):
            c = corpus.by_hit[h]
            r = cands[h]
            why = ["hybrid:final", f"hybrid:cos={r['cos'] or 0:.3f}"]
            if r["gs"]:
                why.append(f"hybrid:evidence_graph={r['gs'][0]:.3f} hops={r['gs'][2]}")
            if r["ga"]:
                why.append(f"hybrid:semantic_graph={r['ga'][0]:.3f} hops={r['ga'][2]}")
            ranked.append(Ranked(c, s, why, False, 0, qualified_id(c, service)))
        hits, used = pack(ranked, token_budget)
        return ContextBundle(incident_id=evidence.incident_id, mode=mode if mode in ("L", "G") else "G",  # type: ignore[arg-type]
                             token_budget=token_budget, tokens_used=used, hits=hits)  # fmt: skip
