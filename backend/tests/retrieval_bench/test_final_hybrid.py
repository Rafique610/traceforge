# ruff: noqa: E501
from traceforge.retrieval_next.final import Config, decide, rank


def _rec(cands, access=None, sources=(), anchors=0):
    c = {
        "cands": cands,
        "anchor_sources": list(sources),
        "n_struct_anchors": anchors,
        "max_cos": 0.6,
    }
    return {"access": access, "conds": {"A": c, "B": c}}


CANDS = {
    "sym:lab/a/app/x.py::f": {
        "path": "lab/a/app/x.py",
        "kind": "symbol",
        "cos": 0.6,
        "gs": None,
        "ga": [1.0, 1, 0],
        "bm25": None,
    },
    "sym:lab/a/app/y.py::g": {
        "path": "lab/a/app/y.py",
        "kind": "symbol",
        "cos": 0.5,
        "gs": [2.0, 1, 1],
        "ga": None,
        "bm25": None,
    },
    "sym:lab/b/app/z.py::h": {
        "path": "lab/b/app/z.py",
        "kind": "symbol",
        "cos": 0.6,
        "gs": None,
        "ga": [1.0, 1, 0],
        "bm25": None,
    },
    "test:lab/a/tests/t.py::t": {
        "path": "lab/a/tests/t.py",
        "kind": "test",
        "cos": 0.9,
        "gs": None,
        "ga": None,
        "bm25": None,
    },
}


def test_rank_excludes_tests_and_penalises_other_services():
    r, s = rank(_rec(CANDS)["conds"]["A"], "a", Config())
    assert "test:lab/a/tests/t.py::t" not in r
    assert r.index("sym:lab/a/app/x.py::f") < r.index("sym:lab/b/app/z.py::h")
    assert s == sorted(s, reverse=True)


def test_rank_is_deterministic_and_bm25_weight_zero_ignores_bm25():
    cands = {h: {**v, "bm25": 100.0 if h.endswith("::h") else None} for h, v in CANDS.items()}
    cfg = Config(w={"cos": 0.5, "gs": 0.5, "ga": 0.5, "bm25": 0.0})
    assert rank(_rec(cands)["conds"]["A"], "a", cfg) == rank(_rec(CANDS)["conds"]["A"], "a", cfg)


def test_hierarchical_pruning_keeps_evidence_anchored_candidates():
    r, _ = rank(_rec(CANDS)["conds"]["A"], "a", Config(files=1))
    assert "sym:lab/a/app/y.py::g" in r  # reached from an evidence anchor: never pruned


def test_decisions():
    cfg = Config()
    acc = {"denied": ["lab/a/defaults.toml"], "reason": "denied"}
    d = decide(_rec(CANDS, access=acc), "A", "", 1, cfg)
    assert d.action == "request_access" and d.paths == ("lab/a/defaults.toml",)
    assert (
        decide(
            _rec(CANDS), "B", "ERROR x\nredis.exceptions.ConnectionError: refused", 0, cfg
        ).action
        == "runtime_dependency"
    )
    assert (
        decide(_rec(CANDS), "B", "INFO retry 1 failed (ConnectionError)", 0, cfg).action == "answer"
    )
    assert (
        decide(_rec(CANDS), "A", "ERROR ConnectionError", 2, cfg).action == "answer"
    )  # reproduced in-process
    assert decide(_rec(CANDS), "A", "", 0, cfg).action == "abstain"  # nothing fails visibly
    assert decide(_rec(CANDS), "B", "", 0, cfg).action == "answer"
