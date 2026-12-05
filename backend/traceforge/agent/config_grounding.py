"""A4 condition flag for configuration grounding, kept OUTSIDE the frozen RC1 file set.

Problem (A4, 2026-12-05): TF-A4 recorded evidence is incident-only (one `issue` item). For 35 of
53 configuration cases in the v1.1 test split the gold key never appears in that text, so the
frozen v5 handoff check (`handoff.validate_target`: a config key must occur in an evidence item)
turns every such diagnosis, right or wrong, into an abstention, although the agent was shown the
key by retrieval.

Condition `cfgctx` (TRACEFORGE_CFG_GROUNDING=retrieved): config-key hits the context source
actually retrieved from the repository snapshot are appended to the evidence bundle as `config`
items (scope=static, basis=declared, origin=retrieved_context:<node_id>). The validator itself is
unchanged: a key still has to occur in evidence, and it can now be grounded only by a config entry
that the system retrieved from the repo, never by text the model wrote. Applied uniformly to every
case (also application-code cases) in the run. Default (unset) is byte-identical to before.
"""

from __future__ import annotations

import hashlib
import os
from typing import Any

from traceforge.contracts.evidence import EvidenceItem


def grounding_mode() -> str:
    m = os.environ.get("TRACEFORGE_CFG_GROUNDING", "").strip().lower()
    return "retrieved_config" if m == "retrieved" else "incident_only"


class RetrievedConfigGrounding:
    """ContextSource wrapper: same retrieval, plus retrieved config hits admitted as evidence."""

    def __init__(self, inner: Any) -> None:
        self.inner = inner
        self.admitted: list[str] = []

    def __getattr__(self, name: str) -> Any:
        return getattr(self.inner, name)

    def retrieve(self, evidence: Any, *a: Any, **k: Any) -> Any:
        ctx = self.inner.retrieve(evidence, *a, **k)
        items = getattr(evidence, "items", None)
        if items is None:
            return ctx
        have = {i.sha256 for i in items}
        for h in getattr(ctx, "hits", []):
            if getattr(h, "kind", None) != "config_key":
                continue
            content = f"{h.node_id}: {h.excerpt}".strip()
            sha = hashlib.sha256(content.encode()).hexdigest()
            if sha in have:
                continue
            items.append(
                EvidenceItem(
                    id=f"EV-{len(items) + 1:04d}",
                    kind="config",
                    service=getattr(evidence, "service", None) or _service(items),
                    content=content,
                    sha256=sha,
                    path=h.path,
                    line=h.start_line,
                    scope="static",
                    basis="declared",
                    origin=f"retrieved_context:{h.node_id}"[:120],
                )
            )
            have.add(sha)
            self.admitted.append(h.node_id)
        return ctx


def _service(items: list) -> str:
    return items[0].service if items else "unknown"


def apply(sources: Any) -> Any:
    if grounding_mode() != "retrieved_config":
        return sources
    from dataclasses import replace

    return replace(sources, context=RetrievedConfigGrounding(sources.context))
