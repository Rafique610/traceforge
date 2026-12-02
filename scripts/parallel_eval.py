"""Thin CLI over traceforge.evaluation.scheduler: run runner jobs on AxForge key slots 1 and 2,
or on owner-authorised BeatAPI accounts worker_1..worker_6 (one process per account).

  python scripts/parallel_eval.py --jobs jobs.json [--state runs/scheduler_state.json]
         [--slots 1,2] [--dry-run] [--retry-failed]
  python scripts/parallel_eval.py --provider beatapi --slots worker_1,worker_2 --jobs jobs.json

BeatAPI: every listed account must have its key configured by the owner (checked by label; no key
is read out or printed). Put the F1 job of a case batch after its F0 job (`deps`) so the shared
first attempt is served from the response cache instead of being sent twice.

jobs.json: {"jobs": [{"id": "l0", "args": ["--manifest", ..., "--axforge-billing-verified"],
"done_glob": "runs/x/l0/records/*.json", "deps": [], "slot": "auto"}]}. Reads no key; the real
requests happen inside the runner processes. See the scheduler module docstring for the policy.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))

from traceforge.agent import axforge, beatapi  # noqa: E402
from traceforge.evaluation import scheduler  # noqa: E402


def missing_beatapi_keys(accounts: tuple[str, ...]) -> list[str]:
    """Labels of accounts with no key configured (by label only; values are never returned)."""
    from traceforge.agent.gateway import beatapi_key
    from traceforge.config import Settings

    return [a for a in accounts if not beatapi_key(Settings(beatapi_account=a))]


def main(argv: list[str] | None = None, runner: scheduler.CommandRunner | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--jobs", type=Path, required=True)
    ap.add_argument("--state", type=Path, default=ROOT / "runs" / "scheduler_state.json")
    ap.add_argument("--provider", choices=["axforge", "beatapi"], default="axforge")
    ap.add_argument(
        "--slots", help="AxForge: 1 or 1,2 (default 1,2); BeatAPI: worker_1,worker_2,..."
    )
    ap.add_argument("--base-dir", type=Path, default=ROOT, help="done_glob is relative to this")
    ap.add_argument("--dry-run", action="store_true", help="print the plan, run nothing")
    ap.add_argument("--retry-failed", action="store_true", help="re-queue failed jobs (manual)")
    a = ap.parse_args(argv)
    beat = a.provider == "beatapi"
    raw = a.slots or ("worker_1" if beat else "1,2")
    slots = tuple(s.strip() for s in raw.split(",") if s.strip())
    allowed = beatapi.ACCOUNTS if beat else scheduler.SLOTS
    if not slots or len(set(slots)) != len(slots) or any(s not in allowed for s in slots):
        print(
            f"refused: --slots must be distinct values from {', '.join(allowed)}", file=sys.stderr
        )
        return 2
    if beat and not a.dry_run and (missing := missing_beatapi_keys(slots)):
        print(f"refused: no key configured for {', '.join(missing)}", file=sys.stderr)
        return 2
    if not beat and "2" in slots and not a.dry_run and not axforge.slot2_enabled():
        print("refused: key slot 2 is not enabled by the owner", file=sys.stderr)
        return 2
    sched = scheduler.Scheduler(
        scheduler.load_jobs(a.jobs),
        a.state,
        runner
        or scheduler.subprocess_runner(BACKEND, a.state.parent / "scheduler_logs", a.provider),
        base_dir=a.base_dir,
        slots=slots,
        pacing_file=beatapi.state_file if beat else axforge.pacing_path,
        retry_failed=a.retry_failed,
    )
    if a.dry_run:
        print(json.dumps(sched.plan(), indent=2))
        return 0
    try:
        result = sched.run()
    except scheduler.SchedulerBusy as e:
        print(f"refused: {e}", file=sys.stderr)
        return 3
    print(json.dumps(result, indent=2))
    return 0 if not result["jobs"].get("failed") and not result["jobs"].get("pending") else 1


if __name__ == "__main__":
    sys.exit(main())
