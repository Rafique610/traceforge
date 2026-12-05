# ruff: noqa: E501
"""D7 performance and cost (A4 §4): per-request and per-case latency, tokens, cost and failure rate.

Sources: runs/baseten_usage.jsonl (every Baseten request: tokens, cached tokens, latency, HTTP status,
cost at list price) and the ledger (per-case wall time = finished_at - started_at, requests, tokens).
Per condition: Baseten GLM-5.3-Flash test/replicate/robustness conditions. Output: results/d4/cost_latency.json
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pct(xs, q):
    xs = sorted(xs)
    return round(xs[min(len(xs) - 1, int(q * (len(xs) - 1) + 0.5))], 2) if xs else None


def ts(x):
    if x is None:
        return None
    if isinstance(x, (int, float)):
        return float(x)
    try:
        return datetime.fromisoformat(str(x).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None


def main():
    use = [json.loads(x) for x in open(ROOT / "runs/baseten_usage.jsonl", encoding="utf-8") if x.strip()]
    ok = [u for u in use if u.get("ok")]
    lat = [u["latency_ms"] / 1000 for u in ok if u.get("latency_ms")]
    res = {"requests": {
        "total": len(use), "failed_or_retried": sum(not u.get("ok") for u in use),
        "failure_rate": round(sum(not u.get("ok") for u in use) / len(use), 4),
        "latency_s_p50": pct(lat, 0.5), "latency_s_p95": pct(lat, 0.95),
        "input_tokens": sum(u.get("input_tokens") or 0 for u in use), "cached_input_tokens": sum(u.get("cached_tokens") or 0 for u in use),
        "output_tokens": sum(u.get("output_tokens") or 0 for u in use),
        "cost_usd_total_list_price": round(sum(u.get("cost_usd", 0) for u in use), 4),
        "cost_usd_per_request_mean": round(sum(u.get("cost_usd", 0) for u in use) / len(use), 6),
        "fallback_provider_used": 0, "note": "no fallback provider exists (Baseten only); failures = HTTP 429/5xx/connection, retried by the gateway",
    }}
    by_run = defaultdict(float)
    for u in use:
        if u.get("run_id"):
            by_run[u["run_id"]] += u.get("cost_usd", 0)
    led = [json.loads(x) for x in open(ROOT / "results/a4_ledger/ledger.jsonl", encoding="utf-8")]
    per = defaultdict(list)
    for r in led:
        if r.get("provider") != "baseten" or not r.get("run_dir") or r["status"] == "INTERRUPTED":
            continue
        a, b = ts(r.get("started_at")), ts(r.get("finished_at"))
        per[f"{r['workload']} | {r['condition'].split('/zai')[0]}"].append({"wall": (b - a) if a and b and b > a else None, "req": r.get("request_count") or 0,
                                                                          "tin": r.get("input_tokens") or 0, "tout": r.get("output_tokens") or 0, "cost": by_run.get(r.get("run_id"), 0.0)})
    res["per_case_by_condition"] = {k: {"cases": len(v), "wall_s_p50": pct([x["wall"] for x in v if x["wall"]], 0.5), "wall_s_p95": pct([x["wall"] for x in v if x["wall"]], 0.95),
                                        "requests_mean": round(sum(x["req"] for x in v) / len(v), 2), "tokens_in_mean": round(sum(x["tin"] for x in v) / len(v)),
                                        "tokens_out_mean": round(sum(x["tout"] for x in v) / len(v)), "cost_usd_per_case_mean": round(sum(x["cost"] for x in v) / len(v), 5),
                                        "cost_usd_total": round(sum(x["cost"] for x in v), 4)} for k, v in sorted(per.items())}
    out = ROOT / "results/d4/cost_latency.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
