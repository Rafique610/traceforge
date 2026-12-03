"""A clean service's visible suite, 3x in the real sandbox: `task lab:suite SERVICE=<name>`.

The admission check for a lab service (ADR 0004 §3.6 step 1): green and identical every time.
"""

import argparse
import shutil
import sys
import tempfile
from pathlib import Path

from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.faultgen.validate import CaseReport, _green, _stable, default_runner_factory


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="traceforge.tfa4.suite")
    ap.add_argument("service")
    args = ap.parse_args(argv)
    lab = lab_tree.repo_root() / "lab"
    if args.service not in lab_tree.services(lab):
        print(f"unknown service {args.service!r}: no lab/{args.service}/tests")
        return 1
    work = Path(tempfile.mkdtemp(prefix="tf-suite-"))
    try:
        tree = materialize("", work / "tree", lab, args.service)
        run = default_runner_factory(lab_tree.datasets_dir(), args.service)(tree)
        rep = CaseReport(args.service, "-", "-", None)
        first = _stable(rep, "clean", run, tree, f"suite-{args.service}", "visible")
    finally:
        shutil.rmtree(work, ignore_errors=True)
    ok = _green(first) and not rep.problems
    print(f"base_sha: {lab_tree.base_sha(lab, args.service)}")
    for name, value in rep.checks.items():
        print(f"{name}: {value}")
    for line in rep.problems + ([f"error: {first[3]}"] if first[3] else []):
        print(f"PROBLEM: {line}")
    print(f"{args.service}: {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
