"""ADR 0004 §4.3 scoring rules for the A4 retrieval experiment (P5-S18). Pure functions.

Unit of ranking: function/method or config key (hit ids). File metrics derive from the symbol list.
- Fewer than k results: missing ranks are misses (no padding).
- Ties: a method that reports scores gets each tie group (equal score) placed at its pessimistic
  (worst) rank; a method that breaks ties by a documented rule passes `scores=None`.
- Strict recall@k: all gold in the top k (1/0). Any recall@k: at least one gold in the top k (1/0).
- MRR: reciprocal rank of the first gold. nDCG@10: binary relevance over all gold.
- Gold-file / gold-symbol accuracy@1: rank-1 item's file is a gold file / rank-1 item is gold.
- Root-cause localization: all gold in the top 10 (= strict recall@10).
- Evidence coverage: share of dependency-path nodes present in the returned list.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

KS = (1, 5, 10)


def pessimistic_ranks(ranked: Sequence[str], scores: Sequence[float] | None) -> dict[str, int]:
    """1-based rank per id; with scores, every member of a tie group gets the group's last rank."""
    if scores is None:
        return {i: n for n, i in enumerate(ranked, 1)}
    if len(scores) != len(ranked):
        raise ValueError("scores must align with ranked")
    out: dict[str, int] = {}
    n = 0
    while n < len(ranked):
        m = n
        while m + 1 < len(ranked) and scores[m + 1] == scores[n]:
            m += 1
        for j in range(n, m + 1):
            out[ranked[j]] = m + 1
        n = m + 1
    return out


def score_case(
    ranked: Sequence[str],
    gold: set[str] | frozenset[str],
    file_of: Callable[[str], str | None],
    path_nodes: set[str] | frozenset[str] = frozenset(),
    scores: Sequence[float] | None = None,
    k_max: int = 10,
) -> dict[str, float]:
    if not gold:
        raise ValueError("score_case needs at least one gold id (controls are scored separately)")
    ranked = list(dict.fromkeys(ranked))[:k_max]
    rank = pessimistic_ranks(ranked, None if scores is None else list(scores)[: len(ranked)])
    gold_ranks = sorted(rank[g] for g in gold if g in rank)
    m: dict[str, float] = {}
    for k in KS:
        hit = [r for r in gold_ranks if r <= k]
        m[f"recall_strict@{k}"] = float(len(hit) == len(gold))
        m[f"recall_any@{k}"] = float(bool(hit))
    m["mrr"] = 1.0 / gold_ranks[0] if gold_ranks else 0.0
    dcg = sum(1.0 / math.log2(r + 1) for r in gold_ranks if r <= 10)
    idcg = sum(1.0 / math.log2(n + 1) for n in range(1, min(len(gold), 10) + 1))
    m["ndcg@10"] = dcg / idcg
    top = [i for i in ranked if rank[i] == 1] if ranked else []
    first = top[-1] if len(top) == 1 else None  # a tie at rank 1 has no single rank-1 item
    gold_files = {file_of(g) for g in gold} - {None}
    m["gold_symbol_acc@1"] = float(first in gold) if first else 0.0
    m["gold_file_acc@1"] = float(file_of(first) in gold_files) if first else 0.0
    m["root_cause_localized"] = m["recall_strict@10"]
    m["evidence_coverage"] = (
        len(set(ranked) & set(path_nodes)) / len(path_nodes) if path_nodes else float("nan")
    )
    return m
