"""Retrieval selection for real runs, kept OUTSIDE the frozen RC1 file set (evaluation/fingerprint
FILES), so the RC1 code fingerprint is unchanged and the legacy path stays byte-identical.

TRACEFORGE_RETRIEVAL=hybrid swaps the context source built by agent.real_sources for the evaluated
final hybrid (retrieval_next.live). Anything else (the default) returns the sources unchanged.
"""

from __future__ import annotations

import os
from dataclasses import replace
from pathlib import Path

from traceforge.agent.pipeline import Sources


def retrieval_mode() -> str:
    m = os.environ.get("TRACEFORGE_RETRIEVAL", "legacy").strip().lower()
    return "hybrid" if m == "hybrid" else "legacy"


def select_retrieval(sources: Sources, repo_path: Path) -> Sources:
    if retrieval_mode() != "hybrid":
        return sources
    from traceforge.retrieval_next.live import HybridContextSource

    return replace(sources, context=HybridContextSource(repo_path))
