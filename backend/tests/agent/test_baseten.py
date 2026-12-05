"""Baseten promotional-credit guard: model lock, USD cap, cost, shared rate window."""

import json
import time

import pytest

from traceforge.agent import baseten


def test_only_glm_53_flash():
    baseten.guard_model("zai-org/GLM-5.3-Flash")
    with pytest.raises(baseten.BasetenRefused):
        baseten.guard_model("zai-org/GLM-5.3")


def test_cost_and_cap(tmp_path, monkeypatch):
    assert baseten.cost(1_000_000, 1_000_000) == pytest.approx(0.65)
    assert baseten.cost(1_000_000, 0, cached_in=1_000_000) == pytest.approx(0.03)
    led = tmp_path / "u.jsonl"
    led.write_text(json.dumps({"cost_usd": 4.499}) + "\n")
    monkeypatch.setenv("TRACEFORGE_BASETEN_BUDGET_USD", "4.50")
    with pytest.raises(baseten.BasetenRefused):
        baseten.reserve_check(10_000, 4096, path=led)  # would cross the cap: nothing sent
    monkeypatch.setenv("TRACEFORGE_BASETEN_BUDGET_USD", "5.00")
    assert baseten.reserve_check(10_000, 4096, path=led) > 0


def test_rate_window_admits_up_to_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(baseten, "RPM_LIMIT", 3)
    p = tmp_path / "rate.json"
    p.write_text(json.dumps([[time.time() - 61, 10]]))  # expired entries are pruned
    for _ in range(3):
        assert baseten.acquire_slot(100, path=p) == 0.0
    assert len(json.loads(p.read_text())) == 3
