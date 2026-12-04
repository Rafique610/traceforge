"""Reviewer helper (ADR 0004 §3.7): independent re-execution of one TF-A4 case.

Not benchmark code. Writes datasets/tf-a4/review/<id>/attempt-<n>/review.json and run.txt.
Run from backend/: .venv/Scripts/python.exe ../datasets/tf-a4/review/tools/review_case.py <id> [n]

Independent of `traceforge.tfa4.verify`: patches are applied with `git apply` (not the project's
apply_patch), the gold tree is the broken tree with `git apply -R`, and it is compared byte-for-byte
with the clean snapshot. Runs: broken reproducer x3 + hidden x1, gold reproducer x3 + hidden x3 +
visible x1. Multi-fault cases: each partial fix (gold patch minus one fault's hunks) must keep the
reproducer or hidden suite red. Bias scores: lexical overlap, codeintel graph distance from the
evidence anchors, embedding cosine (local Ollama all-minilm:22m) when available.
"""

import filecmp
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from traceforge.codeintel import build_graph, distance
from traceforge.contracts.test_run import TestRunRequest
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.faultgen.validate import SANDBOX_CFGS
from traceforge.retrieval.routes import match_routes
from traceforge.sandbox import make_run_tests

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"


def git_apply(tree: Path, patch: str, reverse: bool = False) -> None:
    f = tree / ".review.patch"
    f.write_text(patch, "utf-8", newline="\n")
    cmd = ["git", "-c", "core.autocrlf=false", "apply", "--whitespace=nowarn", *(["-R"] if reverse else []), ".review.patch"]
    r = subprocess.run(cmd, cwd=tree, capture_output=True, text=True)
    f.unlink()
    if r.returncode:
        raise RuntimeError(f"git apply {'-R ' if reverse else ''}failed: {r.stderr.strip()}")


def obs(r) -> dict:
    fails = sorted(t.id.split("::")[-1] for t in r.tests if t.outcome != "passed")
    return {"passed": r.passed, "failed": r.failed, "timeout": bool(r.timed_out),
            "error": r.error, "not_passed": fails}  # fmt: skip


def green(o):
    return o["passed"] > 0 and o["failed"] == 0 and not o["timeout"] and o["error"] is None


def red(o):
    return o["failed"] > 0 and not o["timeout"]


def split_patch(patch: str) -> list[str]:
    """Per-file chunks; a single-file patch is split per hunk instead."""
    files = re.split(r"(?m)^(?=--- a/)", patch)
    files = [f for f in files if f.strip()]
    if len(files) > 1:
        return files
    head, *hunks = re.split(r"(?m)^(?=@@ )", files[0])
    return [head + h for h in hunks] if len(hunks) > 1 else files


def tokens(s: str) -> set[str]:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    return {t for t in re.split(r"[^a-z0-9]+", s.lower()) if t}


def lexical_overlap(case: TfA4Case, visible: str) -> float:
    sub = set()
    for s in case.gold_symbols:
        sub |= tokens(s.qualname)
    sub |= set(case.gold_config_keys and tokens(" ".join(case.gold_config_keys)) or ())
    return round(len(sub & tokens(visible)) / len(sub), 2) if sub else 0.0


def graph_distance(case: TfA4Case, tree: Path, repro_src: str, visible: str, conftest_src: str = ""):
    """Min codeintel hop distance from any evidence anchor to any gold node (None = no anchor path).

    Anchors: route handlers for HTTP requests in the reproducer/visible text; lab functions or
    classes the reproducer names (imports, attribute calls), lab functions the reproducer conftest
    calls as `module.func(` and HTTP routes it requests; project frames in the stack trace.
    """
    svc = tree / "lab" / case.service
    g = build_graph(svc, base_sha="review", cache_dir=None)
    pre = f"lab/{case.service}/"
    gold = {f"{k}:{s.path.removeprefix(pre)}::{s.qualname}" for s in case.gold_symbols
            for k in ("func", "method", "class")}  # fmt: skip
    gold = {n for n in gold if n in g} | {f"cfg:{k}" for k in case.gold_config_keys if f"cfg:{k}" in g}
    anchors = set()
    text = repro_src + "\n" + visible
    for m, _q, p in re.findall(r"\.(get|post|put|patch|delete)\(\s*f?([\"'])(/.*?)\2", text):
        p = re.sub(r"\{[^}]*\}", "1", p).split("?")[0]
        anchors |= {r.node_id for r in match_routes(g, m, p)}
    for m, p in re.findall(r"\b(GET|POST|PUT|PATCH|DELETE)\s+(/\S+)", visible):
        anchors |= {r.node_id for r in match_routes(g, m, re.sub(r"\{[^}]*\}", "1", p))}
    names = set(re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", repro_src))
    names |= set(re.findall(r"\b[a-z_]+\.([A-Za-z_][A-Za-z0-9_]*)\(", conftest_src))
    for m, _q, p in re.findall(r"\.(get|post|put|patch|delete)\(\s*f?([\"'])(/.*?)\2", conftest_src):
        p = re.sub(r"\{[^}]*\}", "1", p).split("?")[0]
        anchors |= {r.node_id for r in match_routes(g, m, p)}
    for n, d in g.nx.nodes(data=True):
        if d["kind"] in ("function", "method", "class") and n.rsplit("::", 1)[-1].split(".")[-1] in names:
            anchors.add(n)
    for path, line in re.findall(r'File "([^"]+)", line (\d+)', case.stack_trace):
        from traceforge.codeintel import symbol_at

        p = path.replace("\\", "/").split(pre)[-1].lstrip("/")
        if nid := symbol_at(g, p, int(line)):
            anchors.add(nid)
    best = None
    for a in anchors:
        for b in gold:
            d = distance(g, a, b)
            if d is not None and (best is None or d < best):
                best = d
    return best, sorted(anchors), sorted(gold)


def semantic(case: TfA4Case, visible: str, tree: Path):
    try:
        import numpy as np

        from traceforge.index.embedder import OllamaEmbedder

        e = OllamaEmbedder()
        chunks = []
        for s in case.gold_symbols:
            lines = (tree / s.path).read_text("utf-8").splitlines()
            chunks.append("\n".join(lines[s.start_line - 1 : s.end_line]))
        if not chunks:
            return None
        v = e.embed([visible, *chunks])
        return round(float(np.max(v[1:] @ v[0])), 3)
    except Exception as exc:  # recorded, not hidden
        return f"BLOCKED: {exc}"[:200]


def main(cid: str, attempt: int) -> int:
    cdir = DS / "cases" / cid
    raw = (cdir / "case.json").read_bytes()
    case = TfA4Case.model_validate_json(raw)
    patch = (cdir / "mutation.patch").read_text("utf-8")
    out = DS / "tf-a4" / "review" / cid / f"attempt-{attempt}"
    out.mkdir(parents=True, exist_ok=True)
    rep: dict = {"case_id": cid, "manifest_sha256": hashlib.sha256(raw).hexdigest(),
                 "base_sha_recorded": case.base_sha,
                 "base_sha_now": lab_tree.base_sha(ROOT / "lab", case.service)}  # fmt: skip
    work = Path(tempfile.mkdtemp(prefix="tf-review-"))
    try:
        clean = materialize("", work / "clean", ROOT / "lab", case.service)
        broken = work / "broken"
        shutil.copytree(clean, broken)
        git_apply(broken, patch)
        gold = work / "gold"
        shutil.copytree(broken, gold)
        git_apply(gold, patch, reverse=True)
        cmp = filecmp.dircmp(clean, gold)
        diffs = []

        def walk(d, rel=""):
            diffs.extend(rel + x for x in d.diff_files + d.left_only + d.right_only)
            for k, sd in d.subdirs.items():
                walk(sd, f"{rel}{k}/")

        walk(cmp)
        rep["gold_tree_equals_clean"] = not diffs
        rep["gold_tree_diffs"] = diffs

        def runner(tree):
            return make_run_tests(tree, hidden_dir=DS / "hidden_tests",
                                  reproducer_dir=DS / "reproducers", cfg=SANDBOX_CFGS[case.service])  # fmt: skip

        def run(tree, suite, n):
            rf = runner(tree)
            req = TestRunRequest(case_id=cid, worktree_path=str(tree), suite=suite)
            return [obs(rf(req)) for _ in range(n)]

        rep["broken_reproducer"] = run(broken, "reproducer", 3)
        rep["broken_hidden"] = run(broken, "hidden", 1)
        rep["broken_visible"] = run(broken, "visible", 1)
        rep["gold_reproducer"] = run(gold, "reproducer", 3)
        rep["gold_hidden"] = run(gold, "hidden", 3)
        rep["gold_visible"] = run(gold, "visible", 1)
        partial = []
        if len(case.faults) >= 2:
            chunks = split_patch(patch)
            for i, keep in enumerate(chunks):  # leave chunk i faulty, fix the others
                t = work / f"partial{i}"
                shutil.copytree(broken, t)
                for j, c in enumerate(chunks):
                    if j != i:
                        git_apply(t, c, reverse=True)
                r, h = run(t, "reproducer", 1)[0], run(t, "hidden", 1)[0]
                head = keep.splitlines()[0]
                partial.append({"left_faulty": head, "hunk": keep[:400], "reproducer": r,
                                "hidden": h, "still_red": red(r) or red(h)})  # fmt: skip
        rep["partial_fixes"] = partial
        ok = (
            all(red(o) for o in rep["broken_reproducer"])
            and all(red(o) for o in rep["broken_hidden"])
            and all(green(o) for o in rep["gold_reproducer"] + rep["gold_hidden"] + rep["gold_visible"])
            and rep["gold_tree_equals_clean"]
            and all(p["still_red"] for p in partial)
        )
        rep["sandbox_ok"] = ok
        visible = "\n".join([case.incident_text, case.logs, case.stack_trace, *case.reproduction_steps])
        repro_src = "\n".join(p.read_text("utf-8") for p in sorted((DS / "reproducers" / cid).glob("test_*.py")))
        rep["lexical_overlap"] = lexical_overlap(case, visible)
        conf = DS / "reproducers" / cid / "conftest.py"
        conf_src = conf.read_text("utf-8") if conf.is_file() else ""
        d, anchors, goldn = graph_distance(case, broken, repro_src, visible, conf_src)
        rep["graph_distance"], rep["graph_anchors"], rep["graph_gold_nodes"] = d, anchors, goldn
        rep["semantic_similarity"] = semantic(case, visible, broken)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    (out / "review.json").write_text(json.dumps(rep, indent=2), "utf-8")
    print(json.dumps({k: rep[k] for k in ("case_id", "sandbox_ok", "gold_tree_equals_clean",
          "lexical_overlap", "graph_distance", "semantic_similarity")}))  # fmt: skip
    for k in ("broken_reproducer", "broken_hidden", "broken_visible", "gold_reproducer", "gold_hidden", "gold_visible"):
        print(k, [(o["passed"], o["failed"], o["error"], o["not_passed"][:6]) for o in rep[k]])
    for p in rep["partial_fixes"]:
        print("partial", p["left_faulty"], "still_red" if p["still_red"] else "GREEN")
    return 0 if rep["sandbox_ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 1))
