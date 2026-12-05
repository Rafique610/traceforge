"""A4 cfgctx condition: retrieved config hits become grounding evidence; the frozen validator is
unchanged and still rejects keys the system never retrieved."""

import hashlib
from types import SimpleNamespace

from traceforge.agent import config_grounding
from traceforge.agent.handoff import validate_target
from traceforge.agent.tools import SubmitDiagnosis
from traceforge.contracts.context import ContextBundle, ContextHit
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem


def _evidence() -> EvidenceBundle:
    text = "Quotes now add tax of about seventy percent of the goods."
    return EvidenceBundle(
        incident_id="i1",
        base_sha="a" * 40,
        compose_sha256="b" * 64,
        items=[
            EvidenceItem(
                id="EV-0001", kind="issue", service="shop_api", content=text,
                sha256=hashlib.sha256(text.encode()).hexdigest(),
            )
        ],
    )  # fmt: skip


class _Ctx:
    def retrieve(self, evidence, *a, **k):
        hit = ContextHit(
            node_id="cfg:shop_api.TAX_RATE", kind="config_key", path="lab/compose.yaml",
            start_line=12, end_line=12, score=1.0, reasons=["lexical"], excerpt="TAX_RATE: '0.7'",
        )  # fmt: skip
        return ContextBundle(
            incident_id="i1", mode="G", token_budget=1000, tokens_used=10, hits=[hit]
        )


def _tc(ctx, ev):
    case = SimpleNamespace(service="shop_api")
    return SimpleNamespace(case=case, evidence=ev, ctx=ctx, allowed_path=lambda p: True)


def _diag(key: str) -> SubmitDiagnosis:
    return SubmitDiagnosis(
        cause_class="configuration", config_key=key, supporting_evidence_ids=["EV-0001"]
    )


def test_default_is_incident_only_and_rejects(monkeypatch):
    monkeypatch.delenv("TRACEFORGE_CFG_GROUNDING", raising=False)
    src = SimpleNamespace(context=_Ctx())
    assert config_grounding.apply(src) is src
    ev = _evidence()
    src.context.retrieve(ev)
    assert validate_target(_tc(src.context, ev), _diag("TAX_RATE")) is not None


def test_retrieved_config_grounds_only_retrieved_keys(monkeypatch):
    monkeypatch.setenv("TRACEFORGE_CFG_GROUNDING", "retrieved")
    from dataclasses import dataclass

    @dataclass
    class S:
        context: object

    src = config_grounding.apply(S(_Ctx()))
    ev = _evidence()
    src.context.retrieve(ev)
    src.context.retrieve(ev)  # idempotent: no duplicate items
    assert [i.kind for i in ev.items] == ["issue", "config"]
    assert ev.items[1].origin == "retrieved_context:cfg:shop_api.TAX_RATE"
    assert validate_target(_tc(src.context, ev), _diag("TAX_RATE")) is None
    # a key the system never retrieved is still not grounded
    assert validate_target(_tc(src.context, ev), _diag("SHIPPING_FEE")) is not None
    assert config_grounding.grounding_mode() == "retrieved_config"
