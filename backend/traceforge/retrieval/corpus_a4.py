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


def enable() -> None:
    """Switch the A4 behaviour on for this process (idempotent). Also rebinds `qualified_id`
    in modules that imported the RC1 function by name, and drops corpora built before."""
    global _enabled
    _c._config_chunk = _config_chunk
    _c.qualified_id = qualified_id
    for mod in list(sys.modules.values()):
        if getattr(mod, "qualified_id", None) is _RC1_QUALIFIED_ID:
            mod.qualified_id = qualified_id
    _c._CACHE.clear()
    _enabled = True


def enabled() -> bool:
    return _enabled
