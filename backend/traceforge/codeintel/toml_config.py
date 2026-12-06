"""TOML configuration files as code-graph nodes (opt-in: TRACEFORGE_TOML_GRAPH=on).

Before this module the code graph scanned Python, Compose and .env files only. TOML values were
folded into the declaring settings key's retrieval chunk (retrieval/corpus_a4.py) but had no node,
no line range of their own and no edge, so the graph walk could not reach a TOML declaration.

What this adds (behaviour unchanged unless the flag is on, so the frozen RC1 graph stays identical):
- `parse_toml(text)`: validity check with the stdlib parser (tomllib) plus a line scanner that
  records, for every key and table, its dotted name, start line and end line. Multi-line arrays and
  inline tables are spanned to their closing bracket; comments and strings are ignored when
  counting brackets; array-of-tables headers (`[[x]]`) are recorded with an occurrence index.
  Invalid TOML returns no entries and the parser message (the graph build never fails on it).
- `bind(...)`: a TOML entry declares a settings key when its first name component equals a field of
  a pydantic settings class in the same service folder (`billing/defaults.toml: tax_rate` ->
  `BillingSettings.tax_rate` -> `cfg:BILLING_TAX_RATE`; `[plans.team]` -> `cfg:BILLING_PLANS`).
  Binding never crosses service folders, so shop_api's TAX_RATE is never confused with billing's.
- Nodes `toml:<rel>::<dotted>` (kind `config_value`) with `defined_in` -> file and, when bound,
  `declares_config` -> `cfg:<KEY>` (source "toml").
"""

from __future__ import annotations

import ast
import os
import re
import tomllib

FLAG = "TRACEFORGE_TOML_GRAPH"
SKIP_NAMES = frozenset({"pyproject.toml", "poetry.lock", "Cargo.toml", "uv.lock"})

_HEADER = re.compile(r"^\s*(\[\[?)\s*([^\]]+?)\s*(\]\]?)\s*(?:#.*)?$")
_KEY = re.compile(
    r"""^\s*((?:[A-Za-z0-9_\-]+|"[^"]*"|'[^']*')(?:\s*\.\s*(?:[A-Za-z0-9_\-]+|"[^"]*"|'[^']*'))*)\s*="""
)


def enabled() -> bool:
    return os.environ.get(FLAG, "").strip().lower() in ("1", "on", "true", "yes")


def is_config_toml(name: str) -> bool:
    return name.endswith(".toml") and name not in SKIP_NAMES


def _dotted(raw: str) -> str:
    parts = re.findall(r'"[^"]*"|\'[^\']*\'|[^.\s]+', raw)
    return ".".join(p.strip("\"'") for p in parts)


def _bracket_delta(line: str) -> int:
    """Net [ / { depth change of one line, ignoring brackets inside strings and comments."""
    depth, quote, i = 0, None, 0
    while i < len(line):
        ch = line[i]
        if quote:
            if ch == "\\" and quote == '"':
                i += 2
                continue
            if ch == quote:
                quote = None
        elif ch in "\"'":
            quote = ch
        elif ch == "#":
            break
        elif ch in "[{":
            depth += 1
        elif ch in "]}":
            depth -= 1
        i += 1
    return depth


def parse_toml(text: str) -> dict:
    """-> {"error": str | None, "entries": [{"key", "table", "name", "kind", "line", "end"}]}.

    kind: "key" (key = value) or "table" ([table] / [[array-of-tables]] header). `key` is the full
    dotted name (`plans.team.base_fee`); `table` the enclosing table ("" at top level)."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        return {"error": str(exc), "entries": []}
    lines = text.splitlines()
    entries: list[dict] = []
    table, table_entry = "", None
    aot_seen: dict[str, int] = {}
    depth, open_key = 0, None
    for n, line in enumerate(lines, 1):
        stripped = line.strip()
        if depth > 0:  # continuation of a multi-line value
            depth += _bracket_delta(line)
            if depth <= 0 and open_key is not None:
                open_key["end"] = n
                depth, open_key = 0, None
            continue
        if not stripped or stripped.startswith("#"):
            continue
        h = _HEADER.match(line)
        if h and not _KEY.match(line):
            name = _dotted(h.group(2))
            if h.group(1) == "[[":
                aot_seen[name] = aot_seen.get(name, -1) + 1
                name_full = f"{name}[{aot_seen[name]}]"
            else:
                name_full = name
            if table_entry is not None:
                table_entry["end"] = max(table_entry["line"], _last_content(lines, n - 1))
            table = name_full
            table_entry = {
                "key": name_full,
                "table": name_full,
                "name": name.split(".")[-1],
                "kind": "table",
                "line": n,
                "end": n,
            }
            entries.append(table_entry)
            continue
        k = _KEY.match(line)
        if k:
            key = _dotted(k.group(1))
            full = f"{table}.{key}" if table else key
            e = {
                "key": full,
                "table": table,
                "name": key.split(".")[-1],
                "kind": "key",
                "line": n,
                "end": n,
            }
            entries.append(e)
            d = _bracket_delta(line[k.end() :])
            if d > 0:
                depth, open_key = d, e
    if table_entry is not None:
        table_entry["end"] = max(table_entry["line"], _last_content(lines, len(lines)))
    for e in entries:  # typed value from the real parser (tomllib), not from the line text
        v = _lookup(data, e["key"])
        if v is not _MISSING:
            e["type"] = _type_name(v)
            if e["kind"] == "key":
                e["value"] = repr(v)[:80]
    return {"error": None, "entries": entries}


_MISSING = object()


def _lookup(data, dotted: str):
    cur = data
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", dotted):
        if part.startswith("["):
            i = int(part[1:-1])
            if not isinstance(cur, list) or i >= len(cur):
                return _MISSING
            cur = cur[i]
        elif isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return _MISSING
    return cur


def _type_name(v) -> str:
    names = {dict: "table", list: "array", bool: "bool", int: "int", float: "float", str: "string"}
    return names.get(type(v), type(v).__name__)


def precedence(settings_py: str) -> list[str] | None:
    """Source order of a pydantic settings class, from `settings_customise_sources`'s returned
    tuple (first wins): e.g. ["init", "env", "toml"]; class defaults always come last. None when
    the module does not customise sources (pydantic's default order has no TOML source)."""
    try:
        tree = ast.parse(settings_py)
    except SyntaxError:
        return None
    for fn in ast.walk(tree):
        if not (isinstance(fn, ast.FunctionDef) and fn.name == "settings_customise_sources"):
            continue
        made = {}
        for st in ast.walk(fn):
            if isinstance(st, ast.Assign) and isinstance(st.value, ast.Call):
                f = st.value.func
                name = f.id if isinstance(f, ast.Name) else getattr(f, "attr", "")
                for t in st.targets:
                    if isinstance(t, ast.Name):
                        made[t.id] = name
        for st in ast.walk(fn):
            if isinstance(st, ast.Return) and isinstance(st.value, ast.Tuple):
                order = []
                for el in st.value.elts:
                    n = el.id if isinstance(el, ast.Name) else ""
                    src = made.get(n, n)
                    order.append("toml" if "Toml" in src else "dotenv" if "dotenv" in src else
                                 "env" if "env" in src else "init" if "init" in src else
                                 "secrets" if "secret" in src else src or "?")  # fmt: skip
                return order
    return None


def _last_content(lines: list[str], upto: int) -> int:
    for i in range(upto, 0, -1):
        s = lines[i - 1].strip()
        if s and not s.startswith("#"):
            return i
    return upto


def service_dir(rel: str) -> str:
    """Folder that scopes binding: the top-level folder of the scanned repo (one service each)."""
    return rel.split("/", 1)[0] if "/" in rel else ""


def bind(rel: str, entries: list[dict], fields: dict[str, list[tuple[str, str]]]) -> dict[str, str]:
    """-> {entry key: cfg KEY} for entries whose first component names a settings field declared in
    the same service folder. `fields`: service folder -> [(field name lower, cfg KEY)]."""
    avail = {}
    for name, key in fields.get(service_dir(rel), []):
        avail.setdefault(name, set()).add(key)
    out = {}
    for e in entries:
        head = e["key"].split(".", 1)[0].split("[", 1)[0].lower()
        keys = avail.get(head)
        if keys and len(keys) == 1:  # ambiguous (two settings classes, same field) -> no binding
            out[e["key"]] = next(iter(keys))
    return out
