"""Builders' check of one TF-A4 case: `task case:verify CASE=<id> [-- --fill] [-- --static]`.

Static checks (record, snapshot, test ids, gold spans, patch policy, leaks, uniqueness) and then
the real sandbox runs of faultgen.validate. Exit 0 PASS, 1 FAIL, 2 BLOCKED (could not be run).
One input to the independent review (ADR 0004 §3.7), never proof of acceptance.
"""

import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from pydantic import ValidationError

from traceforge.contracts.case_manifest import REPAIRABLE
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.astspan import find_span, test_ids
from traceforge.faultgen.generate import materialize
from traceforge.faultgen.model import visible_ids
from traceforge.faultgen.patching import PatchError
from traceforge.faultgen.validate import load_case, validate_case
from traceforge.repair.policy import MAX_CHANGED_LINES, check_paths
from traceforge.sandbox.images import SandboxError, docker
from traceforge.tfa4.coverage import load_records, rule_problems

PASS, FAIL, BLOCKED = 0, 1, 2


def _ids(datasets: Path, sub: str, cid: str) -> list[str]:
    d = datasets / sub / cid
    return [
        t
        for p in sorted(d.glob("test_*.py"))
        for t in test_ids(lab_tree.read_lf(p), f"datasets/{sub}/{cid}/{p.name}")
    ]


def derived(raw: dict, patch: str, datasets: Path, lab: Path) -> tuple[dict, list[str]]:
    """The fields a builder never types by hand, computed from the files; plus what blocked that."""
    cid, service = raw.get("case_id", ""), raw.get("service", "")
    out: dict = {
        "base_sha": lab_tree.base_sha(lab, service),
        "visible_test_ids": visible_ids(lab, service),
        "hidden_test_ids": _ids(datasets, "hidden_tests", cid),
    }
    problems = []
    scratch = Path(tempfile.mkdtemp(prefix="tf-case-"))
    try:
        materialize(patch, scratch / "tree", lab, service)
        spans = []
        for sym in raw.get("gold_symbols", []):
            src = lab_tree.read_lf(scratch / "tree" / sym["path"])
            start, end = find_span(src, sym["qualname"])
            spans.append(sym | {"start_line": start, "end_line": end})
        out["gold_symbols"] = spans
    except (PatchError, OSError, LookupError, SyntaxError) as e:
        problems.append(f"cannot read the faulty tree: {e}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    return out, problems


def patch_policy(patch: str, repairable: bool) -> list[str]:
    """The gold fix must be one the product itself is allowed to make (§3.2)."""
    if not repairable:
        return ["a control case must not mutate the tree"] if patch.strip() else []
    if not patch.strip():
        return ["a known-fault case needs mutation.patch"]
    rows = patch.splitlines()
    paths = [r[6:] for r in rows if r.startswith("--- a/")]
    reasons = check_paths(paths, paths)
    changed = sum(r[:1] in ("+", "-") and not r.startswith(("+++", "---")) for r in rows)
    if changed > MAX_CHANGED_LINES:
        reasons.append(f"too_many_lines:{changed}")
    return [f"patch policy: {r}" for r in reasons]


def static_problems(case: TfA4Case, raw: dict, patch: str, datasets: Path, lab: Path) -> list[str]:
    want, problems = derived(raw, patch, datasets, lab)
    have = case.model_dump(mode="json")
    problems += [
        f"{k} does not match the files (run with --fill)" for k, v in want.items() if have[k] != v
    ]
    if case.service not in lab_tree.services(lab):
        problems.append(f"unknown service {case.service!r}: no lab/{case.service}/tests")
    repro = _ids(datasets, "reproducers", case.case_id)
    if case.reproducer_id not in repro:
        problems.append(f"reproducer_id is not a test in datasets/reproducers/{case.case_id}")
    if case.cause_class in REPAIRABLE:
        touched = {r[6:] for r in patch.splitlines() if r.startswith("--- a/")}
        problems += [
            f"patched file {p} missing from gold_files" for p in touched - {*case.gold_files}
        ]
    problems += patch_policy(patch, case.cause_class in REPAIRABLE)
    others, _ = load_records(datasets)  # uniqueness and reuse against every other case
    mine = [x for x in rule_problems(others) if case.case_id in x]
    return problems + mine


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="traceforge.tfa4.verify")
    ap.add_argument("case_id")
    ap.add_argument("--datasets", type=Path, default=lab_tree.datasets_dir())
    ap.add_argument("--fill", action="store_true", help="write the derived fields into case.json")
    ap.add_argument("--static", action="store_true", help="skip the sandbox: not a verification")
    ap.add_argument("--no-live", action="store_true", help="skip the live container-stop check")
    ap.add_argument("--json", type=Path, help="write the report here")
    args = ap.parse_args(argv)
    datasets, lab = args.datasets.resolve(), lab_tree.repo_root() / "lab"
    cdir = datasets / "cases" / args.case_id
    if not (cdir / "case.json").is_file():
        print(f"FAIL: no {cdir / 'case.json'}")
        return FAIL
    raw = json.loads((cdir / "case.json").read_text("utf-8"))
    patch_file = cdir / "mutation.patch"
    patch = patch_file.read_text("utf-8") if patch_file.is_file() else ""
    if args.fill:
        want, blocked = derived(raw, patch, datasets, lab)
        raw |= want
        (cdir / "case.json").write_bytes((json.dumps(raw, indent=2) + "\n").encode("utf-8"))
        print("filled:", ", ".join(want), *blocked, sep="\n  ")
    try:
        case = TfA4Case.model_validate(raw)
    except ValidationError as e:
        print(f"FAIL: invalid case.json\n{e}")
        return FAIL

    problems = static_problems(case, raw, patch, datasets, lab)
    checks: dict[str, str] = {}
    blocked = ""
    if not args.static:
        try:
            if docker("version").returncode != 0:
                blocked = "the Docker daemon is not reachable"
        except SandboxError as e:
            blocked = str(e)
    loaded = load_case(case, datasets)
    if args.static or blocked:
        from traceforge.tfa4.leakscan import scan_case

        try:
            found = scan_case(case, patch, loaded.meta, datasets, lab)
            problems += [f"leakage: {f.text}" for f in found if f.fail]
            checks["leak_review"] = "; ".join(f.text for f in found if not f.fail) or "none"
        except (PatchError, OSError, LookupError, SyntaxError) as e:
            problems.append(f"leakage: cannot scan: {e}")
    else:
        try:
            report = validate_case(loaded, lab=lab, live=not args.no_live)
            problems += report.problems
            checks |= report.checks
        except (SandboxError, PatchError, OSError) as e:
            blocked = f"the sandbox run failed: {e}"

    for k, v in checks.items():
        print(f"  {k}: {v}")
    for p in problems:
        print(f"  PROBLEM: {p}")
    code = FAIL if problems else BLOCKED if blocked else PASS
    result = ("PASS", "FAIL", "BLOCKED")[code]
    if args.static:
        result += " (static only: sandbox not run, not a verification)"
    print(f"{case.case_id}: {result}" + (f" - {blocked}" if blocked else ""))
    if args.json:
        doc = {"case_id": case.case_id, "result": result, "blocked": blocked}
        doc |= {"checks": checks, "problems": problems}
        args.json.write_text(json.dumps(doc, indent=2), "utf-8")
    return code


if __name__ == "__main__":
    sys.exit(main())
