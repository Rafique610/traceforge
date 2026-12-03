"""TF-A4 tooling on a temporary case built from seed shop_api-002 (never a benchmark case)."""

import csv
import json
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from traceforge.contracts.case_manifest import CaseManifest
from traceforge.contracts.test_run import TestOutcome, TestRunResult
from traceforge.contracts.tfa4_case import TAGS, TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import write_case
from traceforge.faultgen.model import build_case
from traceforge.faultgen.seeds import seed_drafts
from traceforge.faultgen.validate import load_cases, validate_case
from traceforge.tfa4 import coverage, verify
from traceforge.tfa4.leakscan import scan_case

LAB = lab_tree.repo_root() / "lab"
CID = "tfa4-selftest"


@pytest.fixture(scope="module")
def seed():
    return next(d for d in seed_drafts(LAB) if d.case_id == "shop_api-002")


@pytest.fixture
def datasets(tmp_path: Path, seed) -> Path:
    built = build_case(seed, LAB)
    write_case(built, tmp_path)
    for sub in ("cases", "reproducers", "hidden_tests"):
        shutil.move(tmp_path / sub / seed.case_id, tmp_path / sub / CID)
    old = built.manifest.model_dump(mode="json")
    record = old | {
        "case_id": CID,
        "reproducer_id": old["reproducer_id"].replace(seed.case_id, CID),
        "hidden_test_ids": [t.replace(seed.case_id, CID) for t in old["hidden_test_ids"]],
        "incident_text": "A wholesale customer reports that their largest permitted order fails.",
        "logs": "POST /orders 422",
        "reproduction_steps": ["Place one order for the largest permitted amount"],
        "gold_files": ["lab/shop_api/app/schemas.py"],
        "faults": [
            {
                "mechanism": "inclusive upper bound made exclusive",
                "cause_class": "application_code",
                "path": "lab/shop_api/app/schemas.py",
                "target": "OrderItemIn.quantity",
                "primary": True,
            }
        ],
        "causal_explanation": "Request validation refuses the largest value the contract allows.",
        "dependency_path": ["POST /orders", "OrderItemIn.quantity"],
        "expected_diagnosis": "application_code: the quantity bound",
        "expected_repair": "make the upper bound inclusive",
        "expected_repaired_result": "the reproducer passes",
        "challenge_tags": ["state_boundary_async", "generic_error"],
        "difficulty": "medium",
        "builder": "rafique",
        "build_assistant": "none",
        "label_provenance": "seeded mutation used only by the tooling tests",
    }
    (tmp_path / "cases" / CID / "case.json").write_text(json.dumps(record), "utf-8")
    return tmp_path


def _record(datasets: Path) -> dict:
    return json.loads((datasets / "cases" / CID / "case.json").read_text("utf-8"))


def _scan(datasets: Path, **changes):
    case = TfA4Case.model_validate(_record(datasets) | changes)
    patch = (datasets / "cases" / CID / "mutation.patch").read_text("utf-8")
    return scan_case(case, patch, {}, datasets, LAB)


def test_a4_record_still_loads_as_the_old_contract(datasets):
    row = _record(datasets) | {"service": "billing"}  # a service added after the contract
    assert CaseManifest.model_validate(row).service == "billing"
    assert TfA4Case.model_validate(row).block == "L-code"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"challenge_tags": ["generic_error"]}, "at least 2"),
        ({"challenge_tags": ["generic_error", "multiple_faults"]}, "multiple_faults"),
        ({"faults": []}, "needs gold_files, faults"),
        ({"gold_files": ["lab/shop_api/app/other.py"]}, "missing from gold_files"),
    ],
)
def test_admission_rules(datasets, change, message):
    with pytest.raises(ValidationError, match=message):
        TfA4Case.model_validate(_record(datasets) | change)


def test_clean_case_has_no_failing_leak(datasets):
    assert [f.text for f in _scan(datasets) if f.fail] == []


@pytest.mark.parametrize(
    "change",
    [
        {"incident_text": "Something in schemas.py rejects the largest permitted order."},
        {"logs": "app.schemas: request rejected"},
        {"stack_trace": "OrderItemIn.quantity failed validation"},
        {"reproduction_steps": ["Run test_upper_bound_is_inclusive and watch it"]},
        {"incident_text": "The field says quantity: int = Field(gt=0, le=100) in the old code."},
    ],
)
def test_planted_leaks_are_caught(datasets, change):
    assert any(f.fail for f in _scan(datasets, **change))


def test_comment_added_by_the_fault_is_a_leak(datasets):
    patch_file = datasets / "cases" / CID / "mutation.patch"
    patch = patch_file.read_text("utf-8").replace("lt=100)\n", "lt=100)  # see schemas.py bound\n")
    found = scan_case(TfA4Case.model_validate(_record(datasets)), patch, {}, datasets, LAB)
    assert any(f.fail and "comment/doc" in f.text for f in found)


def test_coverage_rules_and_outputs(datasets, capsys):
    cases, problems = coverage.load_records(datasets)
    assert problems == [] and coverage.rule_problems(cases) == []
    assert any(s.startswith("block L-code: 0/50") for s in coverage.shortfalls(cases))
    twin = cases[0].model_copy(update={"case_id": "tfa4-twin", "split": "test"})
    bad = coverage.rule_problems([*cases, twin])
    assert any("same root cause" in x for x in bad) and any("both the dev" in x for x in bad)
    assert coverage.main(["--datasets", str(datasets), "--write"]) == 0
    with (datasets / "tf-a4" / "design_matrix.csv").open(encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert rows[0]["generic_error"] == "1" and rows[0]["decoy_function"] == "0"
    assert set(TAGS) <= set(rows[0])
    manifest = datasets / "manifests" / "tf-a4-dev.json"
    assert isinstance(load_cases(datasets, manifest.name)[0].manifest, TfA4Case)
    assert coverage.main(["--datasets", str(datasets), "--require-quotas"]) == 1


def _fake(tree: Path):
    mutated = "lt=100" in (tree / "lab/shop_api/app/schemas.py").read_text("utf-8")

    def run(req):
        ok = not mutated or req.suite == "visible"
        outcome = TestOutcome(id="t", outcome="passed" if ok else "failed")
        return TestRunResult(
            passed=int(ok), failed=int(not ok), tests=[outcome],
            stdout_tail="", duration_ms=1, timed_out=False,
        )  # fmt: skip

    return run


def test_validator_handles_a_hand_built_case_without_meta(datasets):
    (datasets / "cases" / CID / "meta.json").unlink()
    coverage.main(["--datasets", str(datasets), "--write"])
    case = load_cases(datasets, "tf-a4-dev.json")[0]
    report = validate_case(case, _fake, live=False)
    # the seed's visible and hidden tests share the boundary value; meta.json excused it
    assert [p for p in report.problems if "input literals" not in p] == []
    assert "leak_review" in report.checks


def test_verify_static_fill_and_policy(datasets, capsys):
    path = datasets / "cases" / CID / "case.json"
    stale = _record(datasets) | {"base_sha": "0" * 40, "visible_test_ids": []}
    path.write_text(json.dumps(stale), "utf-8")
    args = [CID, "--datasets", str(datasets), "--static"]
    assert verify.main(args) == verify.FAIL
    assert "base_sha does not match" in capsys.readouterr().out
    assert verify.main([*args, "--fill"]) == verify.PASS, capsys.readouterr().out
    assert "not a verification" in capsys.readouterr().out
    assert verify.patch_policy("--- a/lab/shop_api/tests/test_api.py\n+x\n", True)
    assert verify.patch_policy("", True) and verify.patch_policy("+x", False)


def test_a_new_service_does_not_drift_other_cases(tmp_path):
    lab_tree.copy_lab(LAB, tmp_path)
    lab = tmp_path / "lab"
    before = lab_tree.base_sha(lab, "shop_api")
    (lab / "billing" / "tests").mkdir(parents=True)
    (lab / "billing" / "tests" / "test_x.py").write_text("def test_x():\n    pass\n")
    assert lab_tree.base_sha(lab, "shop_api") == before == lab_tree.base_sha(lab)
    assert lab_tree.base_sha(lab, "billing") != before
    assert "billing" in lab_tree.services(lab)
