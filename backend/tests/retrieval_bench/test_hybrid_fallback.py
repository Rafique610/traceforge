"""Product-only fallback of the hybrid context source: off by default, legacy when set."""

from __future__ import annotations

import pytest

from traceforge.retrieval_next import live


class _Boom(Exception):
    pass


def _src(monkeypatch):
    def boom(*a, **k):
        raise _Boom("embedder down")

    monkeypatch.setattr(live, "hybrid_rank", boom)
    src = live.HybridContextSource.__new__(live.HybridContextSource)
    monkeypatch.setattr(live.HybridContextSource, "graph", None)
    src.repo = None
    return src


class _Ev:
    incident_id, items = "i", []


def test_no_fallback_by_default(monkeypatch):
    monkeypatch.delenv("TRACEFORGE_RETRIEVAL_FALLBACK", raising=False)
    with pytest.raises(_Boom):
        _src(monkeypatch).retrieve(_Ev(), None, "G", 1000)


def test_legacy_fallback_when_enabled(monkeypatch):
    monkeypatch.setenv("TRACEFORGE_RETRIEVAL_FALLBACK", "legacy")
    called = {}
    monkeypatch.setattr(
        live.RealContextSource,
        "retrieve",
        lambda self, *a: called.setdefault("legacy", a) and "ctx",
    )
    src = _src(monkeypatch)
    assert src.retrieve(_Ev(), None, "G", 1000) == "ctx"
    assert src.last_timing == {"fallback": "legacy", "error": "_Boom"}
