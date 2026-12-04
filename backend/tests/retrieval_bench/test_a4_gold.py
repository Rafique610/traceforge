"""TF-A4 gold resolution on the pristine lab corpus (audit 4 Dec 2026)."""

import pytest

from traceforge.codeintel import build_graph
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.retrieval.corpus import build_corpus, qualified_id
from traceforge.retrieval_bench.a4_gold import condition_query, resolve_gold

ROOT = lab_tree.repo_root()


@pytest.fixture(scope="module")
def corpus(tmp_path_factory):
    tree = materialize("", tmp_path_factory.mktemp("lab") / "t", ROOT / "lab", "billing")
    return build_corpus(build_graph(tree, base_sha="test", cache_dir=None))


def _case(cid):
    return TfA4Case.model_validate_json((ROOT / "datasets/cases" / cid / "case.json").read_bytes())


def test_every_fault_case_resolves(corpus):
    for d in sorted((ROOT / "datasets/cases").glob("tfa4-*")):
        c = TfA4Case.model_validate_json((d / "case.json").read_bytes())
        if c.cause_class in ("configuration", "application_code"):
            gold, missing = resolve_gold(c, corpus)
            assert gold and not missing, c.case_id


def test_billing_tax_rate_is_not_shop_api(corpus):
    assert resolve_gold(_case("tfa4-087"), corpus)[0] == {"cfg:BILLING_TAX_RATE"}
    assert qualified_id(corpus.by_hit["cfg:TAX_RATE"], "billing") == "cfg:shop_api.TAX_RATE"
    assert qualified_id(corpus.by_hit["cfg:REDIS_HOST"], "worker") == "cfg:worker.REDIS_HOST"


def test_toml_values_are_indexed(corpus):
    assert "net_days = 14" in corpus.by_hit["cfg:BILLING_NET_DAYS"].text
    assert "[plans.team]" in corpus.by_hit["cfg:BILLING_PLANS"].text


def test_condition_b_has_no_test_output_and_a_has_it():
    c = _case("tfa4-089")
    sym = {"items": [{"test_id": "t.py::test_x", "check": "assert a == b", "left": "1",
                      "right": "2", "detail": [], "request": []}]}  # fmt: skip
    b, a = condition_query(c, "B", sym), condition_query(c, "A", sym)
    assert "test_x" not in b and "assert" not in b and c.incident_text in b
    assert "FAILED t.py::test_x" in a and "got 1, expected 2" in a
    for s in c.gold_symbols:
        assert s.path not in b


def test_evidence_access_hides_withheld_and_lists_restricted(tmp_path):
    from traceforge.retrieval_bench.a4_gold import ACCESS_FILE, apply_evidence_access, category

    base = _case("tfa4-089").model_dump()
    (tmp_path / "lab/billing").mkdir(parents=True)
    for access in ("withheld", "restricted"):
        f = tmp_path / "lab/billing/defaults.toml"
        f.write_text("x = 1")
        c = TfA4Case.model_validate(
            base | {"evidence_access": access, "withheld_paths": ["lab/billing/defaults.toml"]}
        )
        apply_evidence_access(c, tmp_path)
        assert not f.exists()
        assert (tmp_path / ACCESS_FILE).exists() == (access == "restricted")
        want = {"withheld": "missing_evidence", "restricted": "access_boundary"}
        assert category(c) == want[access]
