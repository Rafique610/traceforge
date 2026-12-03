"""Gold-leak scan over every model-visible input of a TF-A4 case (ADR 0004 §3.4, §3.7 step 7).

FAIL findings: gold names, patch text or hidden-test content in the incident text, logs, stack
trace, reproduction steps, reproducer files or test names; or in a comment, docstring or document
that the fault itself added to the tree.
REVIEW findings (for the reviewer to read): mentions already present in the clean lab, hidden-test
input strings, and terms the builder excused in meta.json `allowed_terms`.
"""

import ast
import io
import re
import shutil
import tempfile
import tokenize
from pathlib import Path
from typing import NamedTuple

from traceforge.contracts.tfa4_case import MODEL_VISIBLE, TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.leakage import BANNED_WORDS, gold_terms, input_literals
from traceforge.faultgen.patching import apply_patch

MIN_LINE = 15  # shorter patch lines (`return None`, `else:`) match by chance
_DOCS = {".md", ".txt", ".rst"}
_HASH_COMMENTS = {".yaml", ".yml", ".toml", ".ini", ".cfg"}


class Finding(NamedTuple):
    fail: bool
    text: str


def _has(term: str, text: str) -> bool:
    """`term` as a whole identifier, ignoring case."""
    pat = rf"(?<![A-Za-z0-9_]){re.escape(term)}(?![A-Za-z0-9_])"
    return re.search(pat, text, re.IGNORECASE) is not None


def _file_terms(paths: list[str]) -> set[str]:
    out: set[str] = set()
    for p in paths:
        parts = p.split("/")
        if parts[-1] != "__init__.py":
            out |= {p, parts[-1]}
        if len(parts) > 1:
            out.add("/".join(parts[-2:]))
            if p.endswith(".py"):
                out.add(f"{parts[-2]}.{parts[-1][:-3]}")  # logger / import form
    return out


def _patch_lines(patch: str, sign: str) -> set[str]:
    other = "+" if sign == "-" else "-"
    rows = patch.splitlines()
    pick = {r[1:].strip() for r in rows if r.startswith(sign) and not r.startswith(sign * 3)}
    drop = {r[1:].strip() for r in rows if r.startswith(other) and not r.startswith(other * 3)}
    return {x for x in pick - drop if len(x) >= MIN_LINE}


def _commentary(path: Path) -> list[str]:
    """Prose in one tree file: Python comments and docstrings, `#` comments, whole documents."""
    if path.suffix in _DOCS:
        return lab_tree.read_lf(path).splitlines()
    if path.suffix in _HASH_COMMENTS:
        return [x[x.index("#") :] for x in lab_tree.read_lf(path).splitlines() if "#" in x]
    if path.suffix != ".py":
        return []
    src = lab_tree.read_lf(path)
    out = [
        t.string
        for t in tokenize.generate_tokens(io.StringIO(src).readline)
        if t.type == tokenize.COMMENT
    ]
    for node in ast.walk(ast.parse(src)):
        if isinstance(node, ast.Module | ast.ClassDef | ast.FunctionDef | ast.AsyncFunctionDef):
            out += (ast.get_docstring(node) or "").splitlines()
    return out


def _tree_commentary(root: Path, service: str) -> set[tuple[str, str]]:
    return {
        (p.relative_to(root).as_posix(), line.strip())
        for p in lab_tree.lab_files(root / "lab", service)
        for line in _commentary(p)
        if "tests" not in p.parts
    }


def scan_case(m: TfA4Case, patch: str, meta: dict, datasets: Path, lab: Path) -> list[Finding]:
    def read(sub: str) -> dict[str, str]:
        d = datasets / sub / m.case_id
        return {p.name: lab_tree.read_lf(p) for p in sorted(d.glob("*.py"))} if d.is_dir() else {}

    repro, hidden = read("reproducers"), read("hidden_tests")
    scratch = Path(tempfile.mkdtemp(prefix="tf-leak-"))
    try:
        lab_tree.copy_lab(lab, scratch / "clean", m.service)
        lab_tree.copy_lab(lab, scratch / "faulty", m.service)
        if patch:
            apply_patch(scratch / "faulty", patch)
        edited = {s.path: lab_tree.read_lf(scratch / "faulty" / s.path) for s in m.gold_symbols}
        new_prose = _tree_commentary(scratch / "faulty", m.service)
        old_prose = _tree_commentary(scratch / "clean", m.service)
        visible_tests = [
            lab_tree.read_lf(p)
            for p in (scratch / "faulty" / "lab" / m.service / "tests").glob("*.py")
        ]
    finally:
        shutil.rmtree(scratch, ignore_errors=True)

    runtime = meta.get("runtime", {})
    symbols = gold_terms(m, edited, runtime)
    terms = symbols | _file_terms(m.gold_files)
    allowed = set(meta.get("allowed_terms", {}))
    stopped = set(runtime.get("stop", []))
    out: list[Finding] = []

    def hit(where: str, term: str, what: str, fail: bool = True) -> None:
        excused = " (excused in allowed_terms)" if term in allowed else ""
        if term in stopped and not where.startswith("reproducers/"):
            excused = " (a stopped dependency: real logs may name it)"
        out.append(Finding(fail and not excused, f"{where}: {what} {term!r}{excused}"))

    prose = {f: getattr(m, f) for f in MODEL_VISIBLE}
    prose["reproduction_steps"] = "\n".join(m.reproduction_steps)
    prose |= {f"reproducers/{n}": t for n, t in repro.items()}
    patch_text = _patch_lines(patch, "-") | _patch_lines(patch, "+")
    hidden_names = {
        t.rsplit("::", 1)[-1] for t in m.hidden_test_ids if "::" in t
    }  # names, not paths
    hidden_asserts = {
        x.strip()
        for src in hidden.values()
        for x in src.splitlines()
        if x.strip().startswith("assert ") and len(x.strip()) >= 20
    }
    hidden_strings = {
        v for src in hidden.values() for v in input_literals(src) if len(v) >= 6 and "." not in v
    }
    for where, text in prose.items():
        for t in sorted(terms):
            if _has(t, text):
                hit(where, t, "contains gold term")
        for line in sorted(patch_text):
            if line in text:
                hit(where, line, "contains patch text")
        for line in sorted(hidden_names | hidden_asserts):
            if line in text:
                hit(where, line, "contains hidden-test content")
        for v in sorted(hidden_strings):
            if v in text:
                hit(where, v, "shares a hidden-test input", fail=False)
        if found := BANNED_WORDS.search(text):
            hit(where, found.group(0), "contains the word")

    # a test name that spells out a gold symbol points straight at it
    names = [t.rsplit("::", 1)[-1] for t in [*m.visible_test_ids, m.reproducer_id]]
    # gold_terms already holds bare function names; a bare field name is public API
    bare = {t for t in symbols if "." not in t and t != m.fault_family}
    for name in names:
        for t in sorted(bare):
            if len(t) >= 4 and t.lower() in name.lower():
                hit(f"test name {name}", t, "names gold symbol")

    fix_lines = _patch_lines(patch, "-")
    for path, line in sorted(new_prose):
        added = (path, line) not in old_prose
        for t in sorted(terms):
            if _has(t, line):
                hit(f"{path} comment/doc", t, "mentions gold term", fail=added)
        for x in sorted(fix_lines):
            if x in line:
                hit(f"{path} comment/doc", x, "contains the fix line")
    for src in visible_tests:
        for n in sorted(hidden_names):
            if re.search(rf"def {re.escape(n)}\b", src):
                hit("visible tests", n, "repeat hidden test", fail=False)
    return out
