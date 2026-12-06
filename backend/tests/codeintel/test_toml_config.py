"""TOML configuration as graph nodes (codeintel/toml_config.py, opt-in TRACEFORGE_TOML_GRAPH=on)."""

from pathlib import Path

import pytest

from traceforge.codeintel import build_graph
from traceforge.codeintel.toml_config import bind, parse_toml

DOC = """# defaults; env wins
currency = "EUR"   # trailing comment with [brackets] and = sign
tax_rate = "0.20"
weird = "a [ b { c"

[plans.team]
base_fee = "49.00"
charges = [
  { meter = "seats", tiers = [{ unit = "12.00" }] },
  # comment inside an array ]
]

[plans.starter]
base_fee = "5.00"

[[hooks]]
url = "a"

[[hooks]]
url = "b"
"""


def entries(text):
    return {e["key"]: e for e in parse_toml(text)["entries"]}


def test_keys_tables_and_line_ranges():
    e = entries(DOC)
    assert e["currency"]["line"] == 2 and e["tax_rate"]["line"] == 3
    assert e["weird"]["end"] == 4  # brackets inside a string do not open a value
    assert (e["plans.team"]["kind"], e["plans.team"]["line"], e["plans.team"]["end"]) == (
        "table",
        6,
        11,
    )
    assert (e["plans.team.charges"]["line"], e["plans.team.charges"]["end"]) == (8, 11)
    assert e["plans.team.base_fee"]["table"] == "plans.team"


def test_duplicate_looking_keys_stay_distinct():
    e = entries(DOC)
    assert e["plans.team.base_fee"]["line"] == 7
    assert e["plans.starter.base_fee"]["line"] == 14
    assert "hooks[0]" in e and "hooks[1]" in e and e["hooks[1].url"]["line"] == 20


def test_invalid_toml_reports_error_and_no_entries():
    r = parse_toml('a = "unterminated\n[x\n')
    assert r["error"] and r["entries"] == []


def test_binding_is_scoped_to_the_service_folder():
    fields = {
        "billing": [("tax_rate", "BILLING_TAX_RATE"), ("plans", "BILLING_PLANS")],
        "shop_api": [("tax_rate", "TAX_RATE")],
    }
    es = parse_toml(DOC)["entries"]
    b = bind("billing/defaults.toml", es, fields)
    assert b["tax_rate"] == "BILLING_TAX_RATE" and b["plans.team"] == "BILLING_PLANS"
    assert "currency" not in b  # no such settings field: unbound, never guessed
    assert bind("shop_api/x.toml", es, fields)["tax_rate"] == "TAX_RATE"
    ambiguous = {"billing": [("tax_rate", "A"), ("tax_rate", "B")]}
    assert bind("billing/defaults.toml", es, ambiguous) == {}


SETTINGS = """from pydantic_settings import BaseSettings, SettingsConfigDict


class BillingSettings(BaseSettings):
    tax_rate: str = "0.2"
    plans: dict = {}
    model_config = SettingsConfigDict(env_prefix="BILLING_")
"""


def _repo(tmp: Path) -> Path:
    (tmp / "billing").mkdir(parents=True)
    (tmp / "billing" / "settings.py").write_text(SETTINGS)
    (tmp / "billing" / "defaults.toml").write_text(
        'tax_rate = "0.20"\n\n[plans.team]\nbase_fee = "49"\n'
    )
    (tmp / "billing" / "pyproject.toml").write_text('[project]\nname = "x"\n')
    return tmp


def test_graph_nodes_edges_and_flag_off_identity(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    monkeypatch.delenv("TRACEFORGE_TOML_GRAPH", raising=False)
    off = build_graph(repo, base_sha="t", cache_dir=None)
    assert not [n for n, d in off.nx.nodes(data=True) if d["kind"] == "config_value"]
    monkeypatch.setenv("TRACEFORGE_TOML_GRAPH", "on")
    on = build_graph(repo, base_sha="t", cache_dir=None)
    n = "toml:billing/defaults.toml::tax_rate"
    assert n in on.nx and ("cfg:BILLING_TAX_RATE", "declares_config") in [
        (v, d["type"]) for _, v, d in on.nx.out_edges(n, data=True)
    ]
    assert on.node("toml:billing/defaults.toml::plans.team")["end"] == 4
    assert not [x for x in on.nx if x.startswith("toml:billing/pyproject.toml")]
    assert on.content_hash != off.content_hash


def test_toml_edit_rename_and_delete_change_the_graph(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACEFORGE_TOML_GRAPH", "on")
    repo = _repo(tmp_path)
    g1 = build_graph(repo, base_sha="t", cache_dir=None)
    (repo / "billing" / "defaults.toml").write_text(
        'tax_rate = "0.25"\n\n[plans.team]\nbase_fee = "49"\n'
    )
    g2 = build_graph(repo, base_sha="t", cache_dir=None)
    assert g2.content_hash != g1.content_hash  # value edit invalidates corpus/index caches
    (repo / "billing" / "defaults.toml").rename(repo / "billing" / "base.toml")
    g3 = build_graph(repo, base_sha="t", cache_dir=None)
    assert (
        "toml:billing/base.toml::tax_rate" in g3.nx
        and "toml:billing/defaults.toml::tax_rate" not in g3.nx
    )
    (repo / "billing" / "base.toml").unlink()
    g4 = build_graph(repo, base_sha="t", cache_dir=None)
    assert not [x for x in g4.nx if x.startswith("toml:")]


def test_invalid_toml_does_not_break_the_build(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACEFORGE_TOML_GRAPH", "on")
    repo = _repo(tmp_path)
    (repo / "billing" / "defaults.toml").write_text("tax_rate = \n")
    g = build_graph(repo, base_sha="t", cache_dir=None)
    assert g.node("file:billing/defaults.toml").get("error")


def test_a4_corpus_adds_exact_toml_chunks(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACEFORGE_TOML_GRAPH", "on")
    import traceforge.retrieval_next  # noqa: F401  (enables the A4 corpus)
    from traceforge.retrieval.corpus import get_corpus

    repo = _repo(tmp_path)
    toml = 'tax_rate = "0.20"\nnet_days = 14\n\n[plans.team]\nbase_fee = "49"\n'
    (repo / "billing" / "defaults.toml").write_text(toml)
    g = build_graph(repo, base_sha="t", cache_dir=None)
    c = get_corpus(g)
    team = c.by_node["toml:billing/defaults.toml::plans.team"]  # graph walk lands on the key
    assert team.hit_id == "cfg:BILLING_PLANS" and (team.start, team.end) == (4, 5)
    assert c.by_hit["cfg:BILLING_PLANS"].path == "billing/settings.py"  # canonical unit unchanged
    assert any("defaults.toml:4-5" in n for n in c.by_hit["cfg:BILLING_PLANS"].notes)
    # bound TOML entries are not separate index units; an unbound one is, with its own id
    indexed = [x.hit_id for x in c.chunks if x.node_id.startswith("toml:")]
    assert indexed == ["cfg:billing/defaults.toml::net_days"]
    from traceforge.index.identity import make_records

    assert len(make_records(c.chunks, g)) == len(c.chunks)  # unique ids: the index accepts it


@pytest.mark.parametrize("cache", [True, False])
def test_facts_cache_env_reuses_parsed_files(tmp_path, monkeypatch, cache):
    repo = _repo(tmp_path / "r")
    if cache:
        monkeypatch.setenv("TRACEFORGE_GRAPH_CACHE", str(tmp_path / "c"))
    else:
        monkeypatch.delenv("TRACEFORGE_GRAPH_CACHE", raising=False)
    a = build_graph(repo, base_sha="t", cache_dir=None)
    b = build_graph(repo, base_sha="t", cache_dir=None)
    assert a.content_hash == b.content_hash
    assert b.stats["reparsed"] == (0 if cache else 1)


def test_values_and_types_come_from_the_real_parser():
    e = entries(DOC)
    assert (e["tax_rate"]["value"], e["tax_rate"]["type"]) == ("'0.20'", "string")
    assert e["plans.team"]["type"] == "table" and "value" not in e["plans.team"]
    assert e["plans.team.charges"]["type"] == "array"
    assert e["hooks[1].url"]["value"] == "'b'" and e["hooks[1]"]["type"] == "table"
    nested = entries("[a.b]\nc = 1\nd = 1.5\ne = true\n")
    assert [nested[k]["type"] for k in ("a.b.c", "a.b.d", "a.b.e")] == ["int", "float", "bool"]


LAYERED = SETTINGS.replace(
    '    model_config = SettingsConfigDict(env_prefix="BILLING_")\n',
    '    model_config = SettingsConfigDict(env_prefix="BILLING_")\n\n'
    "    @classmethod\n"
    "    def settings_customise_sources(cls, settings_cls, init_settings, env_settings, d, s):\n"
    "        from_file = TomlConfigSettingsSource(settings_cls, toml_file=Path('x'))\n"
    "        return init_settings, env_settings, from_file\n",
)


def test_precedence_is_read_from_the_settings_sources():
    from traceforge.codeintel.toml_config import precedence

    assert precedence(LAYERED) == ["init", "env", "toml"]
    assert precedence(SETTINGS) is None  # pydantic default order: no TOML source
    assert precedence("def broken(:\n") is None
    old = "return init_settings, env_settings, from_file"
    flipped = LAYERED.replace(old, "return from_file, env_settings")
    assert precedence(flipped) == ["toml", "env"]


def test_env_override_relationship_reaches_the_graph_and_the_chunk(tmp_path, monkeypatch):
    monkeypatch.setenv("TRACEFORGE_TOML_GRAPH", "on")
    import traceforge.retrieval_next  # noqa: F401
    from traceforge.retrieval.corpus import get_corpus

    repo = _repo(tmp_path)
    (repo / "billing" / "settings.py").write_text(LAYERED)
    g = build_graph(repo, base_sha="t", cache_dir=None)
    n = g.node("toml:billing/defaults.toml::tax_rate")
    assert n["precedence"] == "init > env BILLING_TAX_RATE > this file > class default"
    assert n["value"] == "'0.20'" and n["type"] == "string"
    notes = get_corpus(g).by_hit["cfg:BILLING_TAX_RATE"].notes
    assert any("precedence: init > env BILLING_TAX_RATE" in x for x in notes)
