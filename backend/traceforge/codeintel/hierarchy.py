# ruff: noqa: E501
"""Layered view of a code graph: Repository > Service > Package > File > Class > Function > Variable.

One function turns a built `Graph` into the single data set behind both the 3D and the 2D views.
Nothing is invented: every node is a node (or a directory of a file) of the real graph, every
parent/child edge is containment read from paths and qualified names, and every cross link is an
edge of the graph (`calls`, `imports`, `reads_config`, `declares_config`, `service_env`,
`service_runs`, `depends_on`). Test files and test functions are left out (counted in `stats`).

Layers follow this repository's schema: a Python module IS a file here, so "Module" and "File" are
one layer ("File / module"); packages are the directories that hold indexed files.
"""

from __future__ import annotations

from pathlib import PurePosixPath

LAYERS = [
    {"index": 0, "key": "repository", "label": "Repository"},
    {"index": 1, "key": "service", "label": "Service"},
    {"index": 2, "key": "package", "label": "Package (directory)"},
    {"index": 3, "key": "file", "label": "File / module"},
    {"index": 4, "key": "class", "label": "Class"},
    {"index": 5, "key": "function", "label": "Function / method"},
    {"index": 6, "key": "variable", "label": "Variable / configuration key"},
]
LINK_TYPES = (
    "calls",
    "imports",
    "reads_config",
    "declares_config",
    "service_env",
    "service_runs",
    "depends_on",
)
ROOT_SERVICE = "(repository root)"
_VARIABLE_KINDS = {"settings_field", "config_key", "config_value"}


def _is_test_path(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return (
        "tests" in parts
        or PurePosixPath(path).name.startswith("test_")
        or PurePosixPath(path).name == "conftest.py"
    )


def build_hierarchy(graph, repo_label: str = "repository") -> dict:  # noqa: ANN001 (codeintel Graph)
    g = graph.nx
    nodes: dict[str, dict] = {}
    excluded = {"test_nodes": 0, "test_files": 0}

    def add(
        nid: str, layer: int, kind: str, name: str, parent: str | None, d: dict | None = None
    ) -> None:
        d = d or {}
        n = {"id": nid, "layer": layer, "kind": kind, "name": name, "parent": parent}
        if d.get("path"):
            n["path"] = d["path"]
        if d.get("start") is not None:
            n["start"], n["end"] = d["start"], d.get("end", d["start"])
        if d.get("signature"):
            n["signature"] = d["signature"]
        nodes[nid] = n

    add("repo", 0, "repository", repo_label, None)

    def service_of(path: str) -> str:
        parts = PurePosixPath(path).parts
        return parts[0] if len(parts) > 1 else ROOT_SERVICE

    def ensure_service(name: str) -> str:
        sid = f"svc:{name}"
        if sid not in nodes:
            add(sid, 1, "service", name, "repo", g.nodes[sid] if sid in g else None)
        return sid

    def ensure_package(path: str) -> str:
        """Parent of a file: the innermost directory below the service, or the service itself."""
        parts = PurePosixPath(path).parts
        svc = ensure_service(service_of(path))
        if len(parts) <= 2:
            return svc
        parent = svc
        for i in range(2, len(parts)):  # directories between the service folder and the file
            pid = "pkg:" + "/".join(parts[:i])
            if pid not in nodes:
                add(pid, 2, "package", parts[i - 1], parent, {"path": "/".join(parts[:i])})
            parent = pid
        return parent

    for _nid, d in sorted(g.nodes(data=True)):
        if d["kind"] == "service":
            ensure_service(d["name"])
    for nid, d in sorted(g.nodes(data=True)):
        k = d["kind"]
        if k == "file":
            if _is_test_path(d["path"]):
                excluded["test_files"] += 1
                continue
            add(nid, 3, "file", PurePosixPath(d["path"]).name, ensure_package(d["path"]), d)
    for _nid, d in sorted(g.nodes(data=True)):
        if d["kind"] == "test":
            excluded["test_nodes"] += 1

    def file_id(path: str) -> str | None:
        fid = f"file:{path}"
        return fid if fid in nodes else None

    for nid, d in sorted(g.nodes(data=True)):  # classes first: methods and fields hang off them
        if d["kind"] == "class" and (fid := file_id(d["path"])):
            add(nid, 4, "class", d.get("name", nid), fid, d)
    for nid, d in sorted(g.nodes(data=True)):
        k = d["kind"]
        if k in ("function", "method") and (fid := file_id(d["path"])):
            qual = d.get("qualname") or d.get("name", "")
            cls = f"class:{d['path']}::{qual.rsplit('.', 1)[0]}" if "." in qual else None
            add(
                nid,
                5,
                "method" if k == "method" else "function",
                d.get("name", qual),
                cls if cls in nodes else fid,
                d,
            )
        elif k in _VARIABLE_KINDS:
            if k == "settings_field":  # field:<path>::<Class>.<name>
                cls = nid.split("::", 1)[-1].rsplit(".", 1)[0]
                parent = f"class:{d['path']}::{cls}"
                parent = parent if parent in nodes else file_id(d["path"])
            else:
                parent = file_id(d.get("path", ""))
            if parent:
                add(nid, 6, k, d.get("name", nid), parent, d)
            elif k == "config_key":  # declared outside an indexed file: keep it under its service
                add(
                    nid,
                    6,
                    k,
                    d.get("name", nid),
                    ensure_service(service_of(d.get("path", "") or "")),
                    d,
                )

    links, seen = [], set()
    for u, v, d in g.edges(data=True):
        if (
            d["reverse"]
            or d["type"] not in LINK_TYPES
            or u not in nodes
            or v not in nodes
            or u == v
        ):
            continue
        key = (u, v, d["type"])
        if key not in seen:
            seen.add(key)
            links.append({"source": u, "target": v, "type": d["type"]})
    links.sort(key=lambda x: (x["type"], x["source"], x["target"]))
    by_layer = {
        L["key"]: sum(1 for n in nodes.values() if n["layer"] == L["index"]) for L in LAYERS
    }
    return {
        "layers": LAYERS,
        "nodes": sorted(nodes.values(), key=lambda n: (n["layer"], n["id"])),
        "links": links,
        "stats": {"by_layer": by_layer, "links": len(links), "excluded": excluded,
                  "graph_content_hash": graph.content_hash},
    }  # fmt: skip
