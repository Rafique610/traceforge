"""Baseten Model APIs (OpenAI-compatible), promotional-credit profile for the A4 experiment.

Endpoint and model id were verified on 2026-12-05 against the account's own model list
(GET https://inference.baseten.co/v1/models): `zai-org/GLM-5.3-Flash`, context 1,048,576,
max completion 131,072, features tools/json_mode/structured_outputs/reasoning, list price
$0.15 / $0.50 per 1M input / output tokens ($0.03 per 1M cached input).

Spend guard (not switchable by a provider setting): every request is recorded in a persistent
ledger (runs/baseten_usage.jsonl) with the provider-reported usage and its cost at list price.
Before a request, spent + worst case (estimated input + full max_tokens output) must stay under
TRACEFORGE_BASETEN_BUDGET_USD (default 1.00 USD); otherwise nothing is sent. A request whose usage
is not reported is charged its worst case. Only the model above is allowed (no fallback model).
The key is read from the environment / .env as `baseten_api` and never written anywhere.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from traceforge.agent.beatapi import FileLock  # OS byte-lock primitive only

BASE_URL = "https://inference.baseten.co/v1"
MODEL = "zai-org/GLM-5.3-Flash"
PRICE_PER_M = {"in": 0.15, "out": 0.50, "cached_in": 0.03}  # USD, account model list 2026-12-05
LEDGER = Path(__file__).resolve().parents[3] / "runs" / "baseten_usage.jsonl"
DEFAULT_BUDGET_USD = 1.00


class BasetenRefused(RuntimeError):
    """Refused before sending: wrong model or the spend cap would be crossed."""


def budget_usd() -> float:
    return float(os.environ.get("TRACEFORGE_BASETEN_BUDGET_USD", DEFAULT_BUDGET_USD))


def guard_model(model: str) -> None:
    if model != MODEL:
        raise BasetenRefused(f"baseten: only {MODEL} is allowed (got {model!r}); no fallback")


def cost(tokens_in: int, tokens_out: int, cached_in: int = 0) -> float:
    fresh = max(0, tokens_in - cached_in)
    return (fresh * PRICE_PER_M["in"] + cached_in * PRICE_PER_M["cached_in"]
            + tokens_out * PRICE_PER_M["out"]) / 1e6  # fmt: skip


def spent(path: Path = LEDGER) -> float:
    if not path.exists():
        return 0.0
    lines = path.read_text("utf-8").splitlines()
    return sum(json.loads(x).get("cost_usd", 0.0) for x in lines if x)


def reserve_check(est_in: int, max_out: int, path: Path = LEDGER) -> float:
    worst = cost(est_in, max_out)
    s = spent(path)
    if s + worst > budget_usd():
        raise BasetenRefused(
            f"baseten: spend cap {budget_usd():.2f} USD would be crossed "
            f"(spent {s:.4f}, this request up to {worst:.4f}); nothing sent"
        )
    return worst


def record(usage, *, model: str, latency_ms: float, worst_usd: float, ok: bool = True,
           status: int | None = None, attempt: int = 0, path: Path = LEDGER) -> dict:  # fmt: skip
    ti = getattr(usage, "prompt_tokens", None) if usage is not None else None
    to = getattr(usage, "completion_tokens", None) if usage is not None else None
    details = getattr(usage, "prompt_tokens_details", None) if usage is not None else None
    cached = (getattr(details, "cached_tokens", None) or 0) if details is not None else 0
    row = {"ts": time.time(), "model": model, "ok": ok, "status": status,
           "latency_ms": round(latency_ms, 1), "case_id": os.environ.get("TRACEFORGE_CASE_ID"),
           "run_id": os.environ.get("TRACEFORGE_RUN_ID"), "attempt": attempt}  # fmt: skip
    if ti is None or to is None:  # unknown usage (or a failure that may have been processed)
        row.update(input_tokens=None, output_tokens=None, cached_tokens=None,
                   cost_usd=worst_usd if ok or status is None or status >= 500 else 0.0,
                   usage_source="worst_case")  # fmt: skip
    else:
        row.update(input_tokens=ti, output_tokens=to, cached_tokens=cached,
                   cost_usd=cost(ti, to, cached), usage_source="provider")  # fmt: skip
    path.parent.mkdir(parents=True, exist_ok=True)
    lock = FileLock(path.with_suffix(".lock"))
    lock.acquire()
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
    finally:
        lock.release()
    return row


# Centralised rate limiter (all processes): sliding 60 s window of request starts, kept under the
# account's verified limits (dashboard, 2026-12-05: 15 requests/min, 100,000 tokens/min) with
# margin.
RPM_LIMIT = int(os.environ.get("TRACEFORGE_BASETEN_RPM", 14))
TPM_LIMIT = int(os.environ.get("TRACEFORGE_BASETEN_TPM", 95_000))
RATE_FILE = LEDGER.with_name("baseten_rate.json")


def acquire_slot(est_tokens: int, path: Path = RATE_FILE) -> float:
    """Block until a request may start; returns seconds waited.

    Never exceeds RPM/TPM in any 60 s.
    """
    import random

    waited, lock = 0.0, FileLock(path.with_suffix(".lock"))
    while True:
        lock.acquire()
        try:
            now = time.time()
            try:
                win = [w for w in json.loads(path.read_text("utf-8")) if now - w[0] < 60]
            except (OSError, ValueError):
                win = []
            if len(win) < RPM_LIMIT and sum(w[1] for w in win) + est_tokens <= TPM_LIMIT:
                win.append([now, est_tokens])
                path.write_text(json.dumps(win), encoding="utf-8")
                return waited
            wait = max(0.5, win[0][0] + 60 - now) if win else 1.0
        finally:
            lock.release()
        wait += random.uniform(0.2, 1.5)  # no synchronised bursts
        time.sleep(wait)
        waited += wait
