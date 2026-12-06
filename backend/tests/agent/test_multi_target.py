"""Bounded multi-target diagnosis (agent/multi_target.py, opt-in TRACEFORGE_MULTI_TARGET=on)."""

from types import SimpleNamespace

import pytest

from traceforge.agent import multi_target as mt
from traceforge.repair import scope as frozen

PRICING = "def price(x):\n    return x * 2\n\n\ndef other():\n    return 1\n"
DISCOUNT = "def apply(x):\n    return x - 1\n\n\ndef unrelated():\n    return 0\n"
SYMBOLS = {
    ("lab/a/pricing.py", "price"),
    ("lab/a/discount.py", "apply"),
    ("lab/a/discount.py", "unrelated"),
}


def tc():
    ev = [
        SimpleNamespace(id="EV-0001", content="checkout total wrong; TAX_RATE"),
        SimpleNamespace(id="EV-0002", content="trace"),
    ]
    return SimpleNamespace(
        evidence=SimpleNamespace(items=ev),
        case=SimpleNamespace(case_id="c", service="a"),
        allowed_path=lambda p: p.startswith("lab/a/") and "/tests/" not in p,
        ctx=SimpleNamespace(read_symbol=lambda case, p, q: "code" if (p, q) in SYMBOLS else None),
    )


def diag(secondary=()):
    cls = mt._schema_class()
    return cls(cause_class="application_code", path="lab/a/pricing.py", qualname="price",
               supporting_evidence_ids=["EV-0001"], observed_symptom="checkout total is wrong",
               secondary_targets=list(secondary))  # fmt: skip


def sec(path, qual, ev=("EV-0002",), reason="must change with price"):
    return mt.SecondaryTarget(
        path=path, qualname=qual, supporting_evidence_ids=list(ev), reason=reason
    )


def scope(d):
    return mt.make_scope_check(frozen.make_scope_check)(d)


def edit(files):
    old = {"lab/a/pricing.py": PRICING, "lab/a/discount.py": DISCOUNT}
    return {p: old[p] for p in files}, files


def test_single_target_is_unchanged():
    d = diag()
    assert mt.validate_secondaries(tc(), d) == []
    old, new = edit({"lab/a/pricing.py": PRICING.replace("x * 2", "x * 3")})
    assert scope(d)(old, new) == frozen.make_scope_check(d)(old, new) == []
    old, new = edit({"lab/a/discount.py": DISCOUNT.replace("x - 1", "x - 2")})
    assert scope(d)(old, new)  # another file without a secondary target is still out of scope


def test_root_cause_in_another_file_needs_that_file_as_primary():
    d = diag()
    old, new = edit({"lab/a/discount.py": DISCOUNT.replace("x - 1", "x - 2")})
    assert scope(d)(old, new) == [f"{frozen.REASON}:lab/a/discount.py"]


def test_two_files_with_coordinated_edits_are_in_scope():
    d = diag([sec("lab/a/discount.py", "apply")])
    assert mt.validate_secondaries(tc(), d) == []
    old, new = edit(
        {
            "lab/a/pricing.py": PRICING.replace("x * 2", "x * 3"),
            "lab/a/discount.py": DISCOUNT.replace("x - 1", "x - 2"),
        }
    )
    assert scope(d)(old, new) == []
    # still bounded: the secondary's other function stays out of scope
    old, new = edit({"lab/a/discount.py": DISCOUNT.replace("return 0", "return 9")})
    assert scope(d)(old, new) and all(r.endswith("discount.py") for r in scope(d)(old, new))


@pytest.mark.parametrize(
    "bad, why",
    [
        (sec("lab/a/tests/test_x.py", "t"), "path not permitted"),
        (sec("lab/a/discount.py", "missing"), "symbol not found"),
        (sec("lab/a/discount.py", "apply", ev=("EV-9999",)), "cites no existing evidence"),
        (sec("lab/a/pricing.py", "price"), "duplicate"),
        (
            mt.SecondaryTarget(config_key="a.NOT_THERE", supporting_evidence_ids=["EV-0001"]),
            "config key not in evidence",
        ),
    ],
)
def test_invalid_secondary_is_dropped_never_patchable(bad, why):
    d = diag([bad])
    dropped = mt.validate_secondaries(tc(), d)
    assert d.secondary_targets == [] and why in dropped[0]
    old, new = edit({"lab/a/discount.py": DISCOUNT.replace("x - 1", "x - 2")})
    assert scope(d)(old, new)  # its file stays out of scope


def test_valid_config_secondary_is_kept():
    d = diag([mt.SecondaryTarget(config_key="a.TAX_RATE", supporting_evidence_ids=["EV-0001"])])
    assert mt.validate_secondaries(tc(), d) == [] and len(d.secondary_targets) == 1


def test_partial_patch_is_reported_incomplete():
    d = diag([sec("lab/a/discount.py", "apply")])
    only_one = (
        "diff --git a/lab/a/pricing.py b/lab/a/pricing.py\n"
        "--- a/lab/a/pricing.py\n+++ b/lab/a/pricing.py\n@@ -1 +1 @@\n"
    )
    assert mt.incomplete(d, only_one) == ["lab/a/discount.py::apply"]
    both = only_one + only_one.replace("pricing", "discount")
    assert mt.incomplete(d, both) == []
    assert mt.incomplete(diag(), only_one) == []  # single target: not applicable


def test_schema_caps_secondaries_and_requires_a_location():
    with pytest.raises(ValueError):
        diag([sec("lab/a/discount.py", "apply")] * 3)
    with pytest.raises(ValueError):
        mt.SecondaryTarget(reason="no location", supporting_evidence_ids=["EV-0001"])


def test_apply_is_off_by_default(monkeypatch):
    monkeypatch.delenv(mt.FLAG, raising=False)
    assert mt.apply() == "off"


def test_apply_installs_schema_and_wrappers_then_restores(monkeypatch):
    from traceforge.agent import handoff, patch, repair_run, tools

    monkeypatch.setattr(mt, "_applied", False)
    monkeypatch.setitem(tools.TOOLS_V5, "submit_diagnosis", tools.TOOLS_V5["submit_diagnosis"])
    frozen = ((handoff, "validate_target"), (repair_run, "make_scope_check"), (patch, "_code"))
    for mod, name in frozen:
        monkeypatch.setattr(mod, name, getattr(mod, name))
    monkeypatch.setenv(mt.FLAG, "on")
    assert mt.apply() == "on" and mt.apply() == "on"  # idempotent
    [spec] = [s for s in tools.tool_schemas(v5=True) if s["function"]["name"] == "submit_diagnosis"]
    props = spec["function"]["parameters"]["properties"]
    assert "secondary_targets" in props and "dropped_secondary" not in props
    raw = (
        '{"cause_class": "application_code", "path": "lab/a/pricing.py", "qualname": "price",'
        ' "supporting_evidence_ids": ["EV-0001"], "observed_symptom": "checkout total is wrong",'
        ' "secondary_targets": [{"path": "lab/a/discount.py", "qualname": "apply",'
        ' "reason": "r", "supporting_evidence_ids": ["EV-0002"]}]}'
    )
    d = tools.TOOLS_V5["submit_diagnosis"][0].model_validate_json(raw)
    assert d.secondary_targets[0].target == "lab/a/discount.py::apply"
    assert "dropped_secondary" not in d.model_dump()
    assert mt.validate_secondaries(tc(), d) == [] and d._dropped_secondary == []
    d.secondary_targets.append(sec("lab/a/discount.py", "missing"))
    assert mt.validate_secondaries(tc(), d) and d._dropped_secondary[0].endswith("symbol not found")
