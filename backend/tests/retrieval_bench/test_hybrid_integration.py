# ruff: noqa: E501
import hashlib

from traceforge.agent.pipeline import Sources
from traceforge.agent.retrieval_select import retrieval_mode, select_retrieval
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem
from traceforge.retrieval.sources import RealContextSource
from traceforge.retrieval_next.final import Config, rank
from traceforge.retrieval_next.improvements import Plus, propagate, rank_plus
from traceforge.retrieval_next.live import HybridContextSource, semantic_text


def _item(n, kind, text, **kw):
    return EvidenceItem(id=f"EV-{n:04d}", kind=kind, service="a", content=text,
                        sha256=hashlib.sha256(text.encode()).hexdigest(), **kw)  # fmt: skip


def test_flag_selects_retriever(monkeypatch, tmp_path):
    base = Sources(None, None, RealContextSource(tmp_path))
    monkeypatch.delenv("TRACEFORGE_RETRIEVAL", raising=False)
    assert select_retrieval(base, tmp_path) is base and retrieval_mode() == "legacy"
    monkeypatch.setenv("TRACEFORGE_RETRIEVAL", "hybrid")
    out = select_retrieval(base, tmp_path)
    assert isinstance(out.context, HybridContextSource) and retrieval_mode() == "hybrid"
    assert type(base.context) is RealContextSource  # the original is not mutated
    monkeypatch.setenv("TRACEFORGE_RETRIEVAL", "legacy")
    assert select_retrieval(base, tmp_path) is base


def test_semantic_text_excludes_test_output_and_findings():
    ev = EvidenceBundle(incident_id="i", base_sha="0" * 40, compose_sha256="0" * 64, items=[
        _item(1, "issue", "totals are off by a cent"),
        _item(2, "log", "ERROR quote 7"),
        _item(3, "issue", "FAILED tests/test_x.py::test_y", origin="visible test run on the base commit (sandbox)"),
        _item(4, "issue", "FINDING rule-3: ..."),
        _item(5, "trace_frame", "File app/x.py line 3"),
    ])  # fmt: skip
    assert semantic_text(ev) == "totals are off by a cent\nERROR quote 7"


CANDS = {
    "sym:lab/a/x.py::f": {
        "path": "lab/a/x.py",
        "kind": "symbol",
        "cos": 0.6,
        "gs": None,
        "ga": [1.0, 1, 0],
        "bm25": None,
    },
    "cfg:K": {
        "path": "lab/a/settings.toml",
        "kind": "config_key",
        "cos": 0.2,
        "gs": None,
        "ga": None,
        "bm25": None,
    },
    "sym:lab/a/y.py::g": {
        "path": "lab/a/y.py",
        "kind": "symbol",
        "cos": 0.5,
        "gs": [2.0, 1, 1],
        "ga": None,
        "bm25": None,
    },
}


def test_rank_plus_off_equals_evaluated_hybrid():
    cfg = Config(
        w={"cos": 0.5, "gs": 0.5, "ga": 0.5, "bm25": 0.0}, w_file=0.0, files=10, off_service=0.2
    )
    assert rank_plus({"cands": CANDS}, "a", cfg, Plus()) == rank({"cands": CANDS}, "a", cfg)


def test_propagation_lifts_key_read_by_a_strong_symbol():
    st = {"sym:lab/a/x.py::f": 1.0, "cfg:K": 0.1}
    out = propagate(st, {"cfg:K": ["sym:lab/a/x.py::f"]}, lam=0.5, mu=0.0)
    assert out["cfg:K"] == 0.6 and out["sym:lab/a/x.py::f"] == 1.0
    assert propagate(st, {"cfg:K": ["sym:lab/a/x.py::f"]}, 0.0, 0.0) is st


def test_rerank_reorders_head_only():
    cfg = Config(
        w={"cos": 0.5, "gs": 0.5, "ga": 0.5, "bm25": 0.0}, w_file=0.0, files=10, off_service=0.2
    )
    base, _ = rank({"cands": CANDS}, "a", cfg)
    rr = {h: float(i) for i, h in enumerate(base)}  # reverse preference
    out, _ = rank_plus({"cands": CANDS}, "a", cfg, Plus(alpha=1.0, rr_k=2), rr_scores=rr)
    assert out[:2] == list(reversed(base[:2])) and out[2:] == base[2:]


def test_rc1_files_are_byte_identical_again():
    from traceforge.agent.rc2.version import RC1_FINGERPRINT
    from traceforge.evaluation.fingerprint import code_fingerprint

    assert code_fingerprint()["sha256"] == RC1_FINGERPRINT


def test_legacy_path_never_enables_the_a4_corpus():
    import subprocess
    import sys

    code = ("import traceforge.evaluation.real_run, traceforge.agent.e2e, traceforge.investigation;"
            "import traceforge.retrieval.corpus_a4 as a; print(a.enabled())")  # fmt: skip
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


def test_a4_corpus_adds_toml_values_and_keeps_cross_service_keys(tmp_path):
    from traceforge.retrieval import corpus, corpus_a4

    corpus_a4.enable()
    assert corpus.qualified_id is corpus_a4.qualified_id
    (tmp_path / "lab/billing").mkdir(parents=True)
    (tmp_path / "lab/billing/settings.py").write_text("class S:\n    net_days: int = 30\n")
    (tmp_path / "lab/billing/billing.toml").write_text("net_days = 14\n")
    vals = corpus_a4._toml_values(tmp_path, "lab/billing/settings.py", "BILLING_NET_DAYS", {})
    assert vals == [("lab/billing/billing.toml", 1, "net_days = 14")]
    ch = corpus.Chunk("n", "cfg:TAX_RATE", "config_key", "lab/shop_api/settings.py", 1, 1,
                      "TAX_RATE", "", [], [], None, [])  # fmt: skip
    assert corpus.qualified_id(ch, "billing") == "cfg:shop_api.TAX_RATE"


def test_control_cases_build_without_a_patch_only_when_recorded(tmp_path):
    import json

    import pytest

    from traceforge.agent.e2e import _mutation

    ctl = tmp_path / "ctl"
    ctl.mkdir()
    (ctl / "case.json").write_text(json.dumps({"faults": []}))
    (ctl / "meta.json").write_text(json.dumps({"notes": "nothing injected in the repository"}))
    assert _mutation(ctl) == ""
    bad = tmp_path / "bad"
    bad.mkdir()
    (bad / "case.json").write_text(json.dumps({"faults": [{"x": 1}]}))
    with pytest.raises(FileNotFoundError):
        _mutation(bad)
    (bad / "mutation.patch").write_text("--- a\n+++ b\n")
    assert _mutation(bad).startswith("--- a")
