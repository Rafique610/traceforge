# ruff: noqa: E501
"""Provider-agnostic, resumable TF-A4 batch driver (pilot | test | replicate | robustness).

One runner process per (case, replicate), so a checkpoint is one finished case: an item is skipped
when its condition tree already holds `cases/<case>.r<k>/run_meta.json` (a `.provider_error.*` dir
does not count, and is kept as history). Provider specifics live only in PROVIDERS below; the
experiment logic (manifest, condition, pipeline, retrieval, grounding, evidence) never changes when
the provider does, and the provider/model/account label are part of the condition directory, so
different providers or models are never mixed under one condition.

  --dry-run prints the plan and the skip list, sends nothing.
  AxForge needs --owner-billing-verified (the owner's dashboard confirmation, passed through to the
  runner's --axforge-billing-verified); the driver never sets it on its own.
  BeatAPI is refused while .cache/beatapi_PAUSE exists or the account has a hard-stop record.

Usage (from backend/):
  .venv/Scripts/python.exe ../scripts/tfa4_batch.py --workload pilot --provider axforge --account 1 \
      --owner-billing-verified [--grounding retrieved] [--workers 1] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PY = BACKEND / (".venv/Scripts/python.exe" if os.name == "nt" else ".venv/bin/python")
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_a4_ledger as L  # noqa: E402

PROVIDERS = {  # the only provider-specific knowledge in the driver
    "axforge": {"model": "glm-5.3-flash", "max_workers": 4, "account_flag": "--axforge-key"},
    "beatapi": {
        "model": "glm-5.3-flash-free",
        "max_workers": 1,
        "account_flag": "--beatapi-account",
    },
    "baseten": {
        "model": "zai-org/GLM-5.3-Flash",
        "max_workers": 8,
        "account_flag": None,
    },  # USD cap: agent/baseten.py
    "openrouter": {"model": None, "max_workers": 1, "account_flag": None},  # model must end ':free'
}
SPLIT = {
    "pilot": ("dev", "tf-a4-dev.json", "runs/evidence_tfa4dev"),
    "test": ("test", "tf-a4-v1.1.json", "runs/evidence_tfa4test"),
    "replicate": ("test", "tf-a4-v1.1.json", "runs/evidence_tfa4test"),
    "robustness": ("test", "tf-a4-v1.1.json", "runs/evidence_tfa4robust"),
}


def plan(workload: str) -> list[tuple[str, int]]:
    if workload == "pilot":
        return [(c, 0) for c in L.PILOT]
    if workload == "test":
        return [(c, 0) for c in sorted(L.load_manifest("test"))]
    if workload == "replicate":
        return [(c, r) for c in L.stratified_replicates(L.load_manifest("test")) for r in (1, 2)]
    rows = [json.loads(x) for x in open(L.ROBUST_FILE, encoding="utf-8")]
    return [(r["case_id"], 0) for r in rows]


def preflight(a) -> None:
    if a.provider == "beatapi":
        sys.path.insert(0, str(BACKEND))
        from traceforge.agent import beatapi as b

        if b.paused() or b.hard_stopped(a.account):
            sys.exit("beatapi: paused or hard-stopped (banned); refusing")
    if a.provider == "axforge" and not a.owner_billing_verified:
        sys.exit("axforge: needs --owner-billing-verified (owner's AxForge dashboard confirmation)")
    if a.provider == "openrouter" and not (a.model or "").endswith(":free"):
        sys.exit("openrouter: --model must be a ':free' id")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workload", required=True, choices=list(SPLIT))
    ap.add_argument("--provider", required=True, choices=list(PROVIDERS))
    ap.add_argument("--model")
    ap.add_argument("--account", help="account/slot LABEL (never a key)")
    ap.add_argument("--grounding", choices=["incident_only", "retrieved"], default="incident_only")
    ap.add_argument("--retrieval", choices=["hybrid", "legacy"], default="hybrid")
    ap.add_argument("--condition", default="G1")
    ap.add_argument(
        "--no-semantic-anchors",
        action="store_true",
        help="single-component ablation: Semantic Anchor Discovery off",
    )
    ap.add_argument(
        "--config-scope",
        choices=["frozen", "declared"],
        default="frozen",
        help="declared: layered-config scope rule (repair/config_scope.py)",
    )
    ap.add_argument(
        "--multi-target",
        action="store_true",
        help="bounded multi-target diagnosis (agent/multi_target.py)",
    )
    ap.add_argument(
        "--toml-graph",
        action="store_true",
        help="TOML config files as graph nodes (codeintel/toml_config.py)",
    )
    ap.add_argument(
        "--permissions",
        choices=["off", "approve_safe", "reject_all"],
        default="off",
        help="permission requests instead of grounding/scope rejections, decided by a declared policy (agent/permissions.py)",
    )
    ap.add_argument(
        "--attempt-recovery",
        action="store_true",
        help="one retry after a truncated patch reply; rejection reasons fed to the next attempt (agent/attempt_recovery.py)",
    )
    ap.add_argument(
        "--repair-v2",
        action="store_true",
        help="RC2 diagnosis-to-repair improvements (agent/repair_v2.py); supersedes --attempt-recovery",
    )
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--case-ids", nargs="+")
    ap.add_argument("--owner-billing-verified", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--rerun-sandbox-errors",
        action="store_true",
        help="also run cases whose only record ended in sandbox_error (infrastructure, not a result); the old record is kept",
    )
    a = ap.parse_args()
    p = PROVIDERS[a.provider]
    a.model = a.model or p["model"]
    split, man, evd = SPLIT[a.workload]
    graph = (
        "off" if (a.retrieval == "hybrid" and a.condition.startswith("L")) else "on"
    )  # revised design: L arm = Graph OFF ablation
    rlabel = (
        a.retrieval
        + ("_graphoff" if graph == "off" else "")
        + ("_noanchors" if a.no_semantic_anchors else "")
        + ("_declscope" if a.config_scope == "declared" else "")
        + ("_multi" if a.multi_target else "")
        + ("_toml" if a.toml_graph else "")
        + (f"_perm-{a.permissions}" if a.permissions != "off" else "")
        + ("_recov" if a.attempt_recovery else "")
        + ("_rc2" if a.repair_v2 else "")
    )
    cond = f"{a.condition}-{rlabel}-v5-{a.grounding}-{a.provider}-{a.model.replace('/', '_').replace(':', '_')}"
    # the frozen test split runs only in --final-rc1 mode; robustness (perturbed copies of test cases)
    # runs there too, in its own tree and with its own evidence dir, so it never mixes with ordinary results
    final = a.workload in ("test", "replicate", "robustness")
    tree = ROOT / "results" / ("final/tfa4" if final else "development/tfa4") / a.workload / cond
    items = [(c, r) for c, r in plan(a.workload) if not a.case_ids or c in a.case_ids]

    def done(c, r):
        metas = list(tree.glob(f"*/cases/{c}.r{r}/run_meta.json"))
        if a.rerun_sandbox_errors and metas:
            return any(
                json.loads(m.read_text("utf-8")).get("failure_category") != "sandbox_error"
                for m in metas
            )
        return bool(metas)

    todo = [(c, r) for c, r in items if not done(c, r)]
    todo = todo[: a.limit] if a.limit else todo
    print(
        f"condition {cond}: {len(items)} planned, {len(items) - len(todo)} already done (skipped), {len(todo)} to run"
    )
    if a.dry_run:
        print(" ", todo)
        return
    preflight(a)
    workers = max(1, min(a.workers, p["max_workers"]))
    env = {
        **os.environ,
        "TRACEFORGE_RETRIEVAL": a.retrieval,
        "TRACEFORGE_LLM_REASONING_EFFORT": "low",
        "TRACEFORGE_CFG_GROUNDING": "retrieved" if a.grounding == "retrieved" else "",
        "TRACEFORGE_HYBRID_GRAPH": graph,
        "TRACEFORGE_HYBRID_ANCHORS": "off" if a.no_semantic_anchors else "on",
        "TRACEFORGE_CONFIG_SCOPE": a.config_scope,
        "TRACEFORGE_MULTI_TARGET": "on" if a.multi_target else "",
        "TRACEFORGE_TOML_GRAPH": "on" if a.toml_graph else "",
        "TRACEFORGE_PERMISSIONS": f"policy:{a.permissions}" if a.permissions != "off" else "",
        "TRACEFORGE_ATTEMPT_RECOVERY": "on" if a.attempt_recovery else "",
        "TRACEFORGE_REPAIR_V2": "on" if a.repair_v2 else "",
    }
    logs = ROOT / "runs" / "tfa4_batch"
    logs.mkdir(parents=True, exist_ok=True)
    stop = {"flag": False}

    def one(item):
        case, rep = item
        if stop["flag"]:
            return case, rep, "skipped (stopped)"
        rid = f"{a.workload}-{case}-r{rep}-{int(time.time())}"
        cmd = [
            str(PY),
            "-m",
            "traceforge.evaluation.runner",
            "--manifest",
            str(ROOT / "datasets/manifests" / man),
            "--condition",
            a.condition,
            "--split",
            split,
            "--run-id",
            rid,
            "--real",
            "--pipeline",
            "v5",
            "--evidence-dir",
            str(ROOT / evd),
            "--provider",
            a.provider,
            "--model",
            a.model,
            "--case-ids",
            case,
            "--replicates",
            "1",
            "--replicate-start",
            str(rep),
            "--out",
            str(tree),
        ]
        if final:
            sys.path.insert(0, str(BACKEND))
            from traceforge.evaluation.fingerprint import code_fingerprint

            cmd += [
                "--final-rc1",
                "--selection",
                str(ROOT / "results/final/tfa4/selection.json"),
                "--rc-fingerprint",
                code_fingerprint()["sha256"],
            ]
        if p["account_flag"] and a.account:
            cmd += [p["account_flag"], a.account]
        if a.provider == "axforge":
            cmd += [
                "--axforge-billing-verified"
            ]  # passed through from the owner's flag (preflight)
        with open(logs / f"{rid}.log", "w", encoding="utf-8") as f:
            rc = subprocess.run(
                cmd,
                cwd=BACKEND,
                env={**env, "TRACEFORGE_CASE_ID": case, "TRACEFORGE_RUN_ID": rid},
                stdout=f,
                stderr=subprocess.STDOUT,
            ).returncode
        text = (logs / f"{rid}.log").read_text("utf-8", errors="replace")
        if (
            rc != 0
            or "provider outage" in text
            or re.search(r"(Error code|status(_code)?)[\s:=]+40[23]\b", text)
        ):  # not bare digits: run ids contain them
            stop["flag"] = (
                True  # first provider/runner failure stops new starts; finished work stays
            )
        return case, rep, (text.strip().splitlines() or ["(no output)"])[-1]

    with ThreadPoolExecutor(workers) as ex:
        for case, rep, last in ex.map(one, todo):
            print(f"{case} r{rep}: {last}", flush=True)
    subprocess.run([str(PY), str(ROOT / "scripts/tfa4_a4_ledger.py"), "build"], cwd=BACKEND)


if __name__ == "__main__":
    main()
