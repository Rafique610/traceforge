"""TF-A4 corpus behaviour, kept OUTSIDE the frozen RC1 file set (evaluation/fingerprint.FILES).

Two changes made for the TF-A4 audit (commits 7069e50, 5eeefdc, 4 Dec 2026) originally edited the
frozen `retrieval/corpus.py`, which broke the RC1 code fingerprint. They live here instead, and
`enable()` switches them on for the A4 code paths only (imported by `retrieval_bench` and
`retrieval_next`, which every A4 script and the hybrid use). The RC1/legacy path never imports
those packages, so it runs byte-identical RC1 code. Behaviour with `enable()` is identical to the
4 Dec commits (checked chunk-for-chunk on the lab repository, see tests).

1. Config-key chunks include the TOML lines that set the key (values next to a settings module).
2. `qualified_id`: a key declared inside another service's folder keeps that service.
"""

from __future__ import annotations

import sys
from pathlib import Path

from traceforge.codeintel import Graph
from traceforge.retrieval import corpus as _c

_RC1_QUALIFIED_ID = _c.qualified_id
_RC1_CONFIG_CHUNK = _c._config_chunk
_enabled = False


def _toml_values(repo: Path, decl_path: str, key: str, src: dict[str, list[str]]):
    """Lines of a TOML file next to a pydantic settings module that set this key's field
    (`net_days = 14`, or a `[plans.*]` table and its body for `BILLING_PLANS`). TOML files are a
    value source for settings fields, not separate retrieval units (TF-A4 audit, 4 Dec 2026)."""
    if not decl_path.endswith("settings.py"):
        return []
    folder = (repo / decl_path).parent
    prefix = folder.name.upper() + "_"
    names = {key.lower(), key[len(prefix) :].lower() if key.startswith(prefix) else key.lower()}
    out = []
    for f in sorted(folder.glob("*.toml")):
        if f.name == "pyproject.toml":
            continue
        rel = f.relative_to(repo).as_posix()
        table = None
        for n, line in enumerate(_c._read_lines(repo, rel, src), 1):
            t = line.strip()
            if t.startswith("["):
                table = t.strip("[]").split(".")[0].strip()
            elif table is None and t.split("=", 1)[0].strip() in names and "=" in t:
                out.append((rel, n, t))
            if table in names and t:
                out.append((rel, n, t))
    return out


def _toml_declarations(graph: Graph, nid: str, src: dict[str, list[str]]) -> list[str]:
    """`# declared in <toml>:<start>-<end> ...` for every TOML node bound to this key."""
    out = []
    edges = sorted(graph.nx.out_edges(nid, data=True), key=lambda x: (x[1], x[2]["provenance"]))
    for _u, v, e in edges:
        if e["type"] != "declared_by" or not v.startswith("toml:"):
            continue
        t = graph.node(v)
        if t.get("toml_kind") == "key" and t.get("table"):
            continue  # a table's own keys are covered by the table range
        prec = f"; precedence: {t['precedence']}" if t.get("precedence") else ""
        if t["start"] == t["end"]:
            line = _c._read_lines(graph.repo, t["path"], src)[t["start"] - 1].strip()
            typ = f" ({t['type']})" if t.get("type") else ""
            out.append(f"# declared in {t['path']}:{t['start']}: {line}{typ}{prec}")
        else:
            span = f"{t['path']}:{t['start']}-{t['end']}"
            out.append(f"# declared in {span} (TOML table [{t['name']}]){prec}")
    return out


def _config_chunk(graph: Graph, nid: str, d: dict, src: dict[str, list[str]]) -> _c.Chunk:
    key = d["name"]
    decl = _c._read_lines(graph.repo, d["path"], src)
    decl_line = decl[d["start"] - 1].strip() if 0 < d["start"] <= len(decl) else key
    notes, names, services = [], [], []
    edges = sorted(graph.nx.out_edges(nid, data=True), key=lambda x: (x[1], x[2]["provenance"]))
    for _u, v, e in edges:
        if e["type"] == "env_of" and v.startswith("svc:"):
            services.append(v[4:])
        if e["type"] != "read_by":
            continue
        vd = graph.node(v)
        label = vd.get("qualname") or vd.get("name") or v
        names.append(label)
        notes.append(f"# read by {vd['kind']} {label} @ {e['provenance']}")
    toml = _toml_values(graph.repo, d["path"], key, src)
    decl = _toml_declarations(graph, nid, src)
    if decl:  # TRACEFORGE_TOML_GRAPH=on: exact TOML locations instead of the first 4 value lines
        notes = decl[:6] + notes
    else:
        notes = [f"# value in {rel}:{n}: {t}" for rel, n, t in toml[:4]] + notes
    values = [f"{r} {t}" for r, _n, t in toml]
    text = " ".join([key, key.lower(), d["path"], decl_line, *names, *values])
    return _c.Chunk(
        nid, f"cfg:{key}", "config_key", d["path"], d["start"], d["end"], key, text,
        [(d["start"], decl_line)], notes[:8], None, sorted(set(services)),
    )  # fmt: skip


def qualified_id(chunk: _c.Chunk, service: str) -> str:
    if chunk.kind != "config_key":
        return chunk.hit_id
    svc = service or (chunk.services[0] if chunk.services else "")
    parts = chunk.path.split("/")
    # a key declared inside another service's folder keeps that service (TF-A4 audit 4 Dec 2026:
    # shop_api's TAX_RATE must not be credited as cfg:billing.TAX_RATE on a billing incident)
    if len(parts) > 2 and parts[0] == "lab" and parts[1] != svc and svc not in chunk.services:
        svc = parts[1]
    return f"cfg:{svc}.{chunk.name}" if svc else chunk.hit_id


TOML_MAX_LINES = 40
_RC1_BUILD_CORPUS = _c.build_corpus


def _toml_chunks(graph: Graph, src: dict[str, list[str]]) -> list[_c.Chunk]:
    """One chunk per top-level TOML key and per TOML table (codeintel.toml_config nodes,
    only present when TRACEFORGE_TOML_GRAPH=on). A chunk bound to a settings key carries that
    key's hit id (`cfg:BILLING_PLANS`) and name, so it scores as the same configuration unit, but
    points at the exact TOML lines (path, start, end) that hold the value."""
    out = []
    for nid, d in sorted(graph.nx.nodes(data=True)):
        if d.get("kind") != "config_value" or (d.get("toml_kind") == "key" and d.get("table")):
            continue
        edges = graph.nx.out_edges(nid, data=True)
        bound = [v for _u, v, e in edges if e["type"] == "declares_config"]
        key = graph.node(bound[0])["name"] if bound else d["name"]
        lines = _c._read_lines(graph.repo, d["path"], src)
        end = min(d["end"], d["start"] + TOML_MAX_LINES - 1, len(lines))
        body = [(i, lines[i - 1]) for i in range(d["start"], end + 1)]
        note = f"# TOML {d['toml_kind']} {d['name']} in {d['path']}:{d['start']}-{d['end']}"
        note += f" declares {key}" if bound else ""
        text = " ".join([key, key.lower(), d["name"], d["path"], *(t for _, t in body)])
        hit = f"cfg:{key}" if bound else f"cfg:{d['path']}::{d['name']}"
        span = (d["path"], d["start"], end)
        out.append(_c.Chunk(nid, hit, "config_key", *span, key, text, body, [note]))
    return out


def build_corpus(graph: Graph) -> _c.Corpus:
    base = _RC1_BUILD_CORPUS(graph)
    extra = _toml_chunks(graph, {})
    if not extra:
        return base
    # A bound TOML chunk shares its key's hit id (`cfg:BILLING_PLANS`). It is NOT a separate
    # retrieval unit: the settings-key chunk already embeds the TOML values (`_toml_values`) and
    # stays canonical (the embedding index needs unique ids). It is reachable through `by_node`,
    # so a graph walk that lands on the TOML node credits the key. Unbound entries (no settings
    # field) have their own `cfg:<path>::<key>` id and are indexed as chunks.
    chunks = base.chunks + [c for c in extra if c.hit_id not in base.by_hit]
    by_hit = dict(base.by_hit)
    for c in extra:
        by_hit.setdefault(c.hit_id, c)
        base._owner[(c.path, c.start)] = c
    by_node = {**base.by_node, **{c.node_id: c for c in extra}}
    return _c.Corpus(chunks, by_node, by_hit, base._spans, base._owner)


def enable() -> None:
    """Switch the A4 behaviour on for this process (idempotent). Also rebinds `qualified_id`
    in modules that imported the RC1 function by name, and drops corpora built before."""
    global _enabled
    _c._config_chunk = _config_chunk
    _c.qualified_id = qualified_id
    _c.build_corpus = build_corpus  # adds TOML chunks only when the graph holds TOML nodes
    for mod in list(sys.modules.values()):
        if getattr(mod, "qualified_id", None) is _RC1_QUALIFIED_ID:
            mod.qualified_id = qualified_id
    _c._CACHE.clear()
    _enabled = True


def enabled() -> bool:
    return _enabled
