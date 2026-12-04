# ruff: noqa: E501
"""Capture the failing-test output (condition A evidence) for TF-A4 cases, once, cached.

Uses the product's own collector (agent.symptom.collect_symptom): visible reproducer + visible suite
on the faulty tree in the local sandbox. Hidden tests are never run. Output:
datasets/tf-a4/retrieval/symptoms/<case_id>.json (skipped when present).
Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_collect_symptoms.py [case_id ...]
"""

import dataclasses
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from traceforge.agent import symptom as sm
from traceforge.agent.real_sources import make_sandbox_run_tests
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
OUT = DS / "tf-a4" / "retrieval" / "symptoms"


def collect(cid: str) -> dict:
    c = TfA4Case.model_validate_json((DS / "cases" / cid / "case.json").read_bytes())
    work = Path(tempfile.mkdtemp())
    try:
        p = DS / "cases" / cid / "mutation.patch"
        tree = materialize(
            p.read_text("utf-8") if p.is_file() else "", work / "t", service=c.service
        )
        subprocess.run(["git", "init", "-q", str(tree)], check=True)
        run = make_sandbox_run_tests(tree, DS, c.service)
        s = sm.collect_symptom(run, str(tree), cid)
        return dataclasses.asdict(s)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def main(ids: list[str]) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    if not ids:
        ids = [json.loads(line)["case_id"] for line in open(DS / "tf-a4/retrieval/queries.jsonl")]
    for cid in ids:
        f = OUT / f"{cid}.json"
        if f.is_file():
            continue
        try:
            d = collect(cid)
        except Exception as e:  # recorded, not hidden
            d = {"status": f"blocked:{type(e).__name__}: {e}"[:300], "items": []}
        f.write_text(json.dumps(d, indent=1), "utf-8")
        print(cid, d["status"], len(d["items"]), flush=True)


main(sys.argv[1:])
