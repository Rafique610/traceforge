"""Pure Graph ranker (ADR 0004 §4.1 "Graph"; P5-S18). No BM25, no lexical scores, no embeddings.

Anchors come from the evidence only (`build_query`: trace frames, config keys named in the evidence;
symptom anchors: failing tests -> covered code, routes, symptom config). From every anchor a bounded
best-first walk (at most MAX_HOPS hops) follows call, config-binding, service, dependency, import
and test edges in both directions (ADR 0004 §4.1). File-definition edges are not walked: they would
make every function in a file as close as a direct caller. A key and the settings field that
reads it are one
unit (no hop). Step cost = 1 / (edge weight x confidence), divided by the target's hub factor.

score(node) = sum over anchors reaching it of strength / (1 + best path cost)
Ranking: -score, then -anchors reaching it, then hit id (documented tie-break; no ties remain).
Test chunks are never returned (gold is code or configuration).
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from traceforge.codeintel import Graph
from traceforge.codeintel.config import REVERSE_OF, UNKNOWN_PREFIX
from traceforge.contracts.evidence import EvidenceBundle
from traceforge.retrieval.anchors import Anchor, build_query
from traceforge.retrieval.corpus import Corpus

MAX_HOPS = 3
WALK_TYPES = ("calls", "reads_config", "declares_config", "service_env", "service_runs",
              "depends_on", "tests_covers", "imports")  # fmt: skip
_FORWARD = {v: k for k, v in REVERSE_OF.items()}


@dataclass(frozen=True)
class GraphHit:
    hit_id: str
    score: float
    anchors: int  # how many anchors reach this node
    hops: int  # fewest hops from any anchor


def _binding(a: dict, b: dict) -> bool:
    return {a["kind"], b["kind"]} == {"config_key", "settings_field"}


def walk(graph: Graph, start: str, max_hops: int = MAX_HOPS) -> dict[str, tuple[float, int]]:
    """Best (cost, hops) per node reachable from `start` within `max_hops` hops (start included)."""
    best: dict[tuple[str, int], float] = {(start, 0): 0.0}
    found: dict[str, tuple[float, int]] = {start: (0.0, 0)}
    heap: list[tuple[float, int, str]] = [(0.0, 0, start)]
    while heap:
        cost, hops, n = heapq.heappop(heap)
        if cost > best.get((n, hops), float("inf")):
            continue
        nd = graph.node(n)
        edges = sorted(graph.nx.out_edges(n, data=True), key=lambda x: (x[1], x[2]["type"]))
        for _u, v, d in edges:
            if _FORWARD.get(d["type"], d["type"]) not in WALK_TYPES or v.startswith(UNKNOWN_PREFIX):
                continue
            vd = graph.node(v)
            if vd["kind"] == "unknown":
                continue
            bind = _binding(nd, vd)
            if hops >= max_hops and not bind:
                continue
            conf = d["confidence"]
            if d.get("unknown"):
                conf = min(conf, graph.config.unknown_confidence)
            step = 0.0 if bind else 1.0 / max(d["weight"] * conf, 1e-6) / vd["hub_factor"]
            nc, nh = cost + step, hops + (0 if bind else 1)
            if nc >= best.get((v, nh), float("inf")):
                continue
            best[(v, nh)] = nc
            heapq.heappush(heap, (nc, nh, v))
            if v not in found or nc < found[v][0]:
                found[v] = (nc, nh)
    return found


def anchors_of(evidence: EvidenceBundle, graph: Graph, service: str = "") -> list[Anchor]:
    """Evidence anchors only. `build_query` also makes BM25 terms; they are discarded here."""
    q = build_query(evidence, graph, service)
    out: list[Anchor] = []
    seen: set[str] = set()
    for a in [*q.anchors, *q.graph_anchors]:
        if a.node_id not in seen:
            seen.add(a.node_id)
            out.append(a)
    return out


def rank_graph(graph: Graph, corpus: Corpus, anchors: list[Anchor], k: int) -> list[GraphHit]:
    score: dict[str, float] = {}
    count: dict[str, int] = {}
    hops: dict[str, int] = {}
    for a in anchors:
        for nid, (cost, h) in walk(graph, a.node_id).items():
            c = corpus.by_node.get(nid)
            if c is None or c.kind == "test":
                continue
            score[c.hit_id] = score.get(c.hit_id, 0.0) + a.strength / (1.0 + cost)
            count[c.hit_id] = count.get(c.hit_id, 0) + 1
            hops[c.hit_id] = min(hops.get(c.hit_id, h), h)
    order = sorted(score, key=lambda i: (-round(score[i], 12), -count[i], i))
    return [GraphHit(i, score[i], count[i], hops[i]) for i in order[:k]]
