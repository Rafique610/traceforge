# ruff: noqa: E501
"""Human-authorized scope expansion (agent/permissions.py, opt-in TRACEFORGE_PERMISSIONS)."""

import hashlib
from types import SimpleNamespace

import pytest

from traceforge.agent import permissions as pm
from traceforge.agent.tools import SubmitDiagnosisV2, validate_diagnosis
from traceforge.contracts.evidence import EvidenceItem
from traceforge.repair import scope as frozen_scope

SETTINGS = 'class BillingSettings:\n    tax_rate: str = "0"\n'
TOML = 'tax_rate = "0.20"\n'
CODE = "def total(x):\n    return x\n\n\ndef other():\n    return 1\n"


def _item(n, kind, text):
    return EvidenceItem(id=f"EV-{n:04d}", kind=kind, service="billing", content=text,
                        sha256=hashlib.sha256(text.encode()).hexdigest())  # fmt: skip


def hit(node="cfg:billing.BILLING_TAX_RATE", path="lab/billing/settings.py"):
    ex = 'tax_rate: str\n# declared in billing/defaults.toml:1: tax_rate = "0.20"\n# read by function build_draft @ x'
    return SimpleNamespace(node_id=node, path=path, excerpt=ex, kind="config_key")


def tc(hits=(), incident="New invoices carry no tax at all."):
    ev = [_item(1, "issue", incident), _item(2, "log", "invoice INV-7 total=100.00 tax=0.00")]
    files = {
        "lab/billing/settings.py": SETTINGS,
        "lab/billing/defaults.toml": TOML,
        "lab/billing/calc.py": CODE,
    }
    ctx = SimpleNamespace(
        retrieved_config=list(hits),
        read_file=lambda case, p: files.get(p),
        read_symbol=lambda case, p, q: "code" if p in files else None,
    )
    return SimpleNamespace(
        evidence=SimpleNamespace(items=ev),
        case=SimpleNamespace(case_id="c", service="billing"),
        ctx=ctx,
        v5=True,
        allowed_path=lambda p: p.startswith("lab/billing/") and ".." not in p,
    )


def cfg_diag(key="billing.tax_rate"):
    return SubmitDiagnosisV2(cause_class="configuration", config_key=key, supporting_evidence_ids=["EV-0002"],
                             observed_symptom="invoices show zero tax", rationale="tax_rate sits in the wrong table")  # fmt: skip


class Recorder:
    def __init__(self, approve=True):
        self.approve, self.seen = approve, []

    def decide(self, req):
        self.seen.append(req)
        return pm.Decision(self.approve, "test")


@pytest.fixture(autouse=True)
def _clean():
    pm.end()
    yield
    pm.end()


def _validate(t, d, frozen=None):
    return pm.wrap_validate_diagnosis(frozen or validate_diagnosis)(d, t)


def test_strict_without_broker_is_unchanged():
    t, d = tc([hit()]), cfg_diag()
    assert any(pm.GROUNDING_ERR in e for e in _validate(t, d))  # no broker: frozen rejection


def test_retrieved_key_raises_a_bound_request_and_approval_grounds_it():
    b = pm.begin(Recorder(True)).broker
    t, d = tc([hit()]), cfg_diag()
    assert _validate(t, d) == []
    [req] = b.seen
    assert (req.kind, req.action, req.config_key) == ("config_key", "write", "billing.tax_rate")
    assert req.files == ["lab/billing/settings.py", "lab/billing/defaults.toml"]
    assert set(req.binding["files"]) == set(req.files) and req.evidence[0]["id"] == "EV-0002"
    assert any("build_draft" in x for x in req.dependencies)
    # the post-diagnosis handoff accepts the granted key only
    va = pm.wrap_validate_target(lambda tc_, dg: "unsupported_target: config key not in evidence")
    assert va(t, d) is None
    assert va(t, cfg_diag("billing.currency")) is not None
    assert _validate(t, d) == [] and len(b.seen) == 1  # same key: no second request


def test_rejection_stops_the_diagnosis_and_records_it():
    st = pm.begin(Recorder(False))
    with pytest.raises(pm.AuthorizationDenied):
        _validate(tc([hit()]), cfg_diag())
    assert st.denied and st.log[0]["decision"]["approved"] is False
    res = pm.wrap_diagnose(lambda *a, **k: (_ for _ in ()).throw(pm.AuthorizationDenied("x")))(tc())
    assert res.diagnosis.abstained and res.failure_reason == "authorization_rejected"


@pytest.mark.parametrize(
    "hits, why",
    [
        ((), "not retrieved"),  # the model named a key retrieval never showed: no request
        ((hit(path="lab/shop_api/app/settings.py"),), "other service"),  # outside the service
        ((hit(node="cfg:billing.BILLING_CURRENCY"),), "different key"),
    ],
)
def test_unjustified_keys_stay_strictly_rejected(hits, why):
    st = pm.begin(Recorder(True))
    errs = _validate(tc(hits), cfg_diag())
    assert any(pm.GROUNDING_ERR in e for e in errs), why
    assert st.broker.seen == [] and st.log[0]["blocked"] is True


def test_no_request_while_other_checks_fail():
    st = pm.begin(Recorder(True))
    d = cfg_diag()

    def frozen(a, tcx):
        return [
            "config key 'tax_rate' appears in no evidence item; check the key name",
            "cite a SYMPTOM item",
        ]

    assert len(_validate(tc([hit()]), d, frozen)) == 2 and st.broker.seen == []


def code_diag():
    return SimpleNamespace(config_key=None, path="lab/billing/calc.py", qualname="total", rationale="r",
                           supporting_evidence_ids=["EV-0002"])  # fmt: skip


def scope_check(approve=True, tests_file=False):
    st = pm.begin(Recorder(approve))
    t = tc()
    factory = pm.wrap_scope_factory(frozen_scope.make_scope_check, lambda: t)
    return st, factory(code_diag())


def test_out_of_target_edit_requests_a_file_write_bound_to_its_content():
    st, check = scope_check(True)
    old = {"lab/billing/calc.py": CODE, "lab/billing/defaults.toml": TOML}
    new = {
        "lab/billing/calc.py": CODE.replace("return x", "return x * 2"),
        "lab/billing/defaults.toml": 'tax_rate = "0.25"\n',
    }
    assert check(old, new) == []
    [req] = st.broker.seen
    assert req.kind == "file_write" and req.files == ["lab/billing/defaults.toml"]
    assert '+tax_rate = "0.25"' in req.intended_change and req.binding["new_sha256"]
    assert check(old, new) == [] and len(st.broker.seen) == 1  # same content: approval reused
    new2 = {**new, "lab/billing/defaults.toml": 'tax_rate = "0.30"\n'}
    assert check(old, new2) == [] and len(st.broker.seen) == 2  # changed after approval: asks again


def test_rejected_file_write_blocks_the_edit_and_further_patches():
    st, check = scope_check(False)
    old = {"lab/billing/defaults.toml": TOML}
    new = {"lab/billing/defaults.toml": 'tax_rate = "0.25"\n'}
    assert check(old, new) == ["authorization_rejected:lab/billing/defaults.toml"] and st.denied
    assert check(old, new) == [f"{frozen_scope.REASON}:lab/billing/defaults.toml"]  # no new request
    assert len(st.broker.seen) == 1


@pytest.mark.parametrize(
    "path", ["lab/billing/tests/test_x.py", "lab/shop_api/app/x.py", "lab/billing/conftest.py"]
)
def test_protected_or_foreign_files_are_never_requested(path):
    st, check = scope_check(True)
    reasons = check({path: "a\n"}, {path: "b\n"})
    assert reasons and st.broker.seen == [] and st.log[0]["blocked"]


def test_policy_broker_and_modes(monkeypatch):
    monkeypatch.setenv(pm.FLAG, "policy:approve_safe")
    assert pm.mode() == "policy:approve_safe" and pm.policy_broker().decide(None).approved
    monkeypatch.setenv(pm.FLAG, "policy:reject_all")
    assert not pm.policy_broker().decide(None).approved
    monkeypatch.setenv(pm.FLAG, "anything")
    assert pm.mode() == "off" and pm.policy_broker() is None and pm.apply() == "off"
