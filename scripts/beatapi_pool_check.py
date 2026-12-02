"""Real-account check of the BeatAPI worker pool (spends a few FREE requests; owner-approved runs).

  python scripts/beatapi_pool_check.py --accounts worker_1 --calls 10 --interval 62
  python scripts/beatapi_pool_check.py --accounts worker_1,worker_2,worker_3 --calls 5

One child process per account (each has its own pacing state, run lock and halt flag), all started
together. Each child sends `--calls` tiny independent prompts on its own account through the real
gateway (retries on, cache off) and reports counts only. No key is ever read out, printed or
written: accounts are named by label (worker_N). Output: runs/pool_check/<stamp>/ (git-ignored).
"""

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))


def _child(account: str, calls: int, interval: float, out: Path) -> int:
    from traceforge.agent import beatapi
    from traceforge.agent.gateway import GatewayError, chat
    from traceforge.config import Settings

    log = out / f"calls_{account}.jsonl"
    s = Settings(
        llm_provider="beatapi",
        llm_model=beatapi.FREE_MODEL,
        beatapi_account=account,
        beatapi_min_interval_s=interval,
        beatapi_max_retries=3,
        llm_call_log=log,
    )
    rows: list[dict] = []
    t0 = time.time()
    with beatapi.single_instance(
        path=beatapi.run_lock_file(account), label=f"pool_check {account}"
    ):
        for i in range(calls):
            t = time.time()
            msg = [
                {
                    "role": "user",
                    "content": f"Reply with the single word OK. (check {i})",
                }
            ]
            try:
                r = chat(msg, settings=s, use_cache=False)
                rows.append({"i": i, "ok": True, "wall_s": round(time.time() - t, 1),
                             "answered": bool((r.content or "").strip())})  # fmt: skip
            except GatewayError as e:  # sanitized by the gateway: status and type only
                rows.append({"i": i, "ok": False, "error": str(e)[:160]})
                break
    elapsed = time.time() - t0
    events = [json.loads(x) for x in log.read_text("utf-8").splitlines()] if log.exists() else []
    retries = [e for e in events if "retry" in e]
    ok = sum(r["ok"] for r in rows)
    summary = {
        "account": account,
        "interval_s": interval,
        "calls_ok": ok,
        "calls_failed": len(rows) - ok,
        "retries": len(retries),
        "rate_limited_429": sum(1 for e in retries if e.get("status") == 429),
        "elapsed_s": round(elapsed, 1),
        "calls_per_min": round(ok / (elapsed / 60), 3) if elapsed > 0 else None,
    }
    (out / f"summary_{account}.json").write_text(json.dumps({**summary, "calls": rows}, indent=1))
    print(json.dumps(summary), flush=True)
    return 0 if ok == calls else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--accounts", default="worker_1")
    ap.add_argument("--calls", type=int, default=10)
    ap.add_argument("--interval", type=float, default=62.0)
    ap.add_argument("--child", help=argparse.SUPPRESS)
    ap.add_argument("--out", type=Path, help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    if a.child:
        return _child(a.child, a.calls, a.interval, a.out)

    from traceforge.agent import beatapi
    from traceforge.agent.gateway import beatapi_key
    from traceforge.config import Settings

    accounts = [x.strip() for x in a.accounts.split(",") if x.strip()]
    if (
        not accounts
        or len(set(accounts)) != len(accounts)
        or any(x not in beatapi.ACCOUNTS for x in accounts)
    ):
        print(
            f"refused: --accounts must be distinct values from {beatapi.ACCOUNTS}",
            file=sys.stderr,
        )
        return 2
    missing = [x for x in accounts if not beatapi_key(Settings(beatapi_account=x))]
    if missing:
        print(f"refused: no key configured for {', '.join(missing)}", file=sys.stderr)
        return 2
    if a.interval < 60:
        print(
            "refused: --interval must be >= 60 s (1 request per minute per account)",
            file=sys.stderr,
        )
        return 2
    out = ROOT / "runs" / "pool_check" / time.strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    procs = [
        subprocess.Popen(
            [
                sys.executable,
                __file__,
                "--child",
                acc,
                "--calls",
                str(a.calls),
                "--interval",
                str(a.interval),
                "--out",
                str(out),
            ],
            cwd=BACKEND,
        )
        for acc in accounts
    ]
    codes = [p.wait() for p in procs]
    wall = time.time() - t0
    per = [json.loads((out / f"summary_{x}.json").read_text()) for x in accounts
           if (out / f"summary_{x}.json").exists()]  # fmt: skip
    total_ok = sum(p["calls_ok"] for p in per)
    agg = {
        "accounts": accounts,
        "calls_ok": total_ok,
        "calls_failed": sum(p["calls_failed"] for p in per),
        "rate_limited_429": sum(p["rate_limited_429"] for p in per),
        "wall_s": round(wall, 1),
        "aggregate_calls_per_min": round(total_ok / (wall / 60), 3) if wall > 0 else None,
        "out": str(out.relative_to(ROOT)),
    }
    (out / "summary.json").write_text(json.dumps({"aggregate": agg, "accounts": per}, indent=1))
    print(json.dumps(agg, indent=1))
    return 0 if all(c == 0 for c in codes) else 1


if __name__ == "__main__":
    sys.exit(main())
