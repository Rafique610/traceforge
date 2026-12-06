# ruff: noqa: E501
"""Layered hierarchy built from a real code graph (codeintel/hierarchy.py)."""

from pathlib import Path

from traceforge.codeintel import build_graph
from traceforge.codeintel.hierarchy import LAYERS, build_hierarchy

SETTINGS = """from pydantic_settings import BaseSettings, SettingsConfigDict


class BillingSettings(BaseSettings):
    tax_rate: str = "0.2"
    model_config = SettingsConfigDict(env_prefix="BILLING_")
"""
APP = """from billing.settings import BillingSettings


class Invoice:
    def total(self, x):
        return helper(x) * BillingSettings.tax_rate


def helper(x):
    return x
"""


def repo(tmp: Path) -> Path:
    (tmp / "billing/routes").mkdir(parents=True)
    (tmp / "billing/tests").mkdir()
    (tmp / "billing/settings.py").write_text(SETTINGS)
    (tmp / "billing/routes/invoices.py").write_text(APP)
    (tmp / "billing/tests/test_x.py").write_text("def test_a():\n    assert True\n")
    (tmp / "top.py").write_text("def t():\n    return 1\n")
    return tmp


def test_every_node_has_a_parent_one_layer_up_or_more_and_ids_are_unique(tmp_path):
    h = build_hierarchy(build_graph(repo(tmp_path), base_sha="t", cache_dir=None), "lab")
    ids = {n["id"] for n in h["nodes"]}
    assert len(ids) == len(h["nodes"]) and [L["key"] for L in LAYERS][0] == "repository"
    by_id = {n["id"]: n for n in h["nodes"]}
    for n in h["nodes"]:
        if n["id"] == "repo":
            continue
        assert n["parent"] in by_id and by_id[n["parent"]]["layer"] < n["layer"]


def test_layers_hold_real_entities_and_tests_are_excluded(tmp_path):
    h = build_hierarchy(build_graph(repo(tmp_path), base_sha="t", cache_dir=None), "lab")
    by_id = {n["id"]: n for n in h["nodes"]}
    assert (
        by_id["svc:billing"]["layer"] == 1
        and by_id["pkg:billing/routes"]["parent"] == "svc:billing"
    )
    assert by_id["file:billing/routes/invoices.py"]["parent"] == "pkg:billing/routes"
    assert by_id["file:billing/settings.py"]["parent"] == "svc:billing"  # no directory between
    assert (
        by_id["class:billing/routes/invoices.py::Invoice"]["parent"]
        == "file:billing/routes/invoices.py"
    )
    m = by_id["func:billing/routes/invoices.py::Invoice.total"]
    assert m["kind"] == "method" and m["parent"] == "class:billing/routes/invoices.py::Invoice"
    assert (
        by_id["func:billing/routes/invoices.py::helper"]["parent"]
        == "file:billing/routes/invoices.py"
    )
    assert by_id["field:billing/settings.py::BillingSettings.tax_rate"]["layer"] == 6
    assert by_id["file:top.py"]["parent"] == "svc:(repository root)"
    assert not [n for n in h["nodes"] if "tests" in n.get("path", "")]
    assert h["stats"]["excluded"]["test_files"] == 1 and h["stats"]["excluded"]["test_nodes"] == 1


def test_links_are_graph_edges_between_included_nodes(tmp_path):
    h = build_hierarchy(build_graph(repo(tmp_path), base_sha="t", cache_dir=None), "lab")
    ids = {n["id"] for n in h["nodes"]}
    assert h["links"] and all(k["source"] in ids and k["target"] in ids for k in h["links"])
    assert {
        "source": "func:billing/routes/invoices.py::Invoice.total",
        "target": "func:billing/routes/invoices.py::helper",
        "type": "calls",
    } in h["links"]


def test_deterministic(tmp_path):
    g = build_graph(repo(tmp_path), base_sha="t", cache_dir=None)
    assert build_hierarchy(g, "lab") == build_hierarchy(g, "lab")
