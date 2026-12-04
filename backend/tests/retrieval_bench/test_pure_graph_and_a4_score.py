"""P5-S18: pure Graph ranker (no BM25) and the ADR 0004 §4.3 scorer."""

import math
from pathlib import Path

import pytest

import traceforge.retrieval.pure_graph as pg
from traceforge.retrieval.anchors import Anchor
from traceforge.retrieval_bench.a4_score import pessimistic_ranks, score_case
from traceforge.retrieval_bench.repo_ctx import build_context

CHAIN = (
    "\n\n".join(
        [
            "def a():\n    return b()",
            "def b():\n    return c()",
            "def c():\n    return d()",
            "def d():\n    return e()",
            "def e():\n    return 1",
            "def lonely():\n    return 2",
        ]
    )
    + "\n"
)


@pytest.fixture()
def chain_ctx(tmp_path: Path):
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "__init__.py").write_text("")
    (tmp_path / "pkg" / "chain.py").write_text(CHAIN)
    return build_context("chain", tmp_path)


def _anchor(ctx, name: str) -> Anchor:
    nid = ctx.corpus.by_hit[f"sym:pkg/chain.py::{name}"].node_id
    return Anchor(nid, "trace", 0, "e1", True)


def _ids(hits):
    return [h.hit_id.rsplit("::", 1)[-1] for h in hits]


def test_traversal_respects_the_hop_cap(chain_ctx):
    g, start = chain_ctx.graph, _anchor(chain_ctx, "a").node_id
    node = {n: chain_ctx.corpus.by_hit[f"sym:pkg/chain.py::{n}"].node_id for n in "abcde"}
    one = pg.walk(g, start, max_hops=1)
    assert node["b"] in one and all(h <= 1 for _c, h in one.values())
    assert all(h <= pg.MAX_HOPS for _c, h in pg.walk(g, start).values())
    hits = pg.rank_graph(g, chain_ctx.corpus, [_anchor(chain_ctx, "a")], 10)
    assert _ids(hits)[0] == "a"  # the anchor itself, distance 0


def test_closer_nodes_rank_higher_and_ranking_is_deterministic(chain_ctx):
    args = (chain_ctx.graph, chain_ctx.corpus, [_anchor(chain_ctx, "a")], 10)
    first = pg.rank_graph(*args)
    assert first == pg.rank_graph(*args)
    order = _ids(first)
    assert order.index("b") < order.index("c") < order.index("d")


def test_two_anchors_add_up(chain_ctx):
    hits = pg.rank_graph(
        chain_ctx.graph, chain_ctx.corpus, [_anchor(chain_ctx, "a"), _anchor(chain_ctx, "e")], 10
    )
    by = {h.hit_id.rsplit("::", 1)[-1]: h for h in hits}
    assert by["c"].anchors == 2 and "lonely" not in by  # unconnected code is never ranked


def test_no_anchor_means_no_result(chain_ctx):
    assert pg.rank_graph(chain_ctx.graph, chain_ctx.corpus, [], 10) == []


def test_pure_graph_never_touches_bm25():
    import ast

    tree = ast.parse(Path(pg.__file__).read_text("utf-8"))
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)}
    mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not any("lexical" in m or "bm25" in m or "embed" in m for m in mods), mods


def test_registered_arm_returns_hit_ids(chain_ctx):
    from traceforge.retrieval_bench.registry import get
    from traceforge.retrieval_bench.types import QueryText

    q = QueryText('File "pkg/chain.py", line 2, in a\nRuntimeError: boom', "q1", None, "chain")
    out = get("RET-GRAPH")(chain_ctx, q, 10)
    assert all(i.startswith(("sym:", "cfg:")) for i in out)


FILES = {"g1": "x.py", "g2": "y.py", "n1": "x.py", "n2": "z.py"}


def test_scorer_strict_and_any_recall():
    m = score_case(["n1", "g1", "n2", "g2"], {"g1", "g2"}, FILES.get)
    assert m["recall_any@1"] == 0 and m["recall_any@5"] == 1
    assert m["recall_strict@1"] == 0 and m["recall_strict@5"] == 1
    assert m["mrr"] == 0.5
    expect = (1 / math.log2(3) + 1 / math.log2(5)) / (1 + 1 / math.log2(3))
    assert m["ndcg@10"] == pytest.approx(expect)
    assert m["gold_symbol_acc@1"] == 0 and m["gold_file_acc@1"] == 1  # n1 shares g1's file


def test_scorer_misses_when_fewer_than_k_and_no_padding():
    m = score_case([], {"g1"}, FILES.get)
    assert m["recall_any@10"] == 0 and m["mrr"] == 0 and m["root_cause_localized"] == 0


def test_ties_are_scored_pessimistically():
    assert pessimistic_ranks(["a", "b", "c"], [0.9, 0.9, 0.1]) == {"a": 2, "b": 2, "c": 3}
    m = score_case(["g1", "n2"], {"g1"}, FILES.get, scores=[0.5, 0.5])
    assert m["mrr"] == 0.5 and m["recall_any@1"] == 0 and m["gold_symbol_acc@1"] == 0


def test_evidence_coverage():
    m = score_case(["g1", "n1"], {"g1"}, FILES.get, path_nodes={"g1", "n1", "n2", "x"})
    assert m["evidence_coverage"] == 0.5
