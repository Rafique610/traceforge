# ruff: noqa: E501
"""Revised-architecture comparison on TF-A4 v1.1 (EVALUATION ONLY). Pure computation over the ledger
(results/a4_ledger/ledger.jsonl, rebuild it first) and the recorded run artifacts.

Conditions (Baseten zai-org/GLM-5.3-Flash only; other providers are never pooled):
  G1 = Graph ON  + Feedback ON   (full revised architecture)      G0 = Graph ON  + Feedback OFF
  L1 = Graph OFF + Feedback ON   (Graph OFF ablation)             L0 = Graph OFF + Feedback OFF
  G1+cfg = G1 with evidence_grounding=retrieved_config (secondary, pre-registered 2026-12-05)
  G1+cfg+declscope = G1+cfg with TRACEFORGE_CONFIG_SCOPE=declared (layered-config scope rule, 6 Dec 2026)
  G1+perm = G1 (incident_only) + permission requests decided by policy approve_safe, declared scope,
            multi-target diagnosis and TOML graph (6 Dec 2026)
Paired tests on identical case ids: exact two-sided McNemar on verified repair; interaction
(G1-G0)-(L1-L0) per case with a percentile bootstrap CI (seed 4009). Replicates: the 20 cases of
datasets/tf-a4/v1.1/replicate_cases.json, r0 from the test run, r1/r2 from the replicate run.
Robustness: 40 perturbed inputs vs the same cases' clean G1 result.
Outputs: results/a4_ledger/revised/{comparison.json, comparison.md}
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_a4_ledger as L  # noqa: E402

MODEL = "baseten:zai-org/GLM-5.3-Flash"
CONDS = {
    "G1": f"G1/hybrid/v5/incident_only/{MODEL}",
    "G0": f"G0/hybrid/v5/incident_only/{MODEL}",
    "L1": f"L1/hybrid_graphoff/v5/incident_only/{MODEL}",
    "L0": f"L0/hybrid_graphoff/v5/incident_only/{MODEL}",
    "G1+cfg": f"G1/hybrid/v5/retrieved_config/{MODEL}",
    "G1-anchors": f"G1/hybrid_noanchors/v5/incident_only/{MODEL}",
    "G1+cfg+declscope": f"G1/hybrid_declscope/v5/retrieved_config/{MODEL}",
    "G1+perm": f"G1/hybrid_declscope_multi_toml_perm-approve_safe/v5/incident_only/{MODEL}",
    # FINAL RUN (6 Dec 2026): best condition + opt-in attempt recovery (agent/attempt_recovery.py)
    "G1+cfg+declscope+recov": f"G1/hybrid_declscope_recov/v5/retrieved_config/{MODEL}",
}
OUT = ROOT / "results/a4_ledger/revised"


def mcnemar(a: list[bool], b: list[bool]) -> dict:
    n01 = sum((not x) and y for x, y in zip(a, b, strict=False))
    n10 = sum(x and (not y) for x, y in zip(a, b, strict=False))
    n = n01 + n10
    p = 1.0 if n == 0 else min(1.0, 2 * sum(comb(n, k) for k in range(0, min(n01, n10) + 1)) / 2**n)
    return {"a_only": n10, "b_only": n01, "p_exact": round(p, 4)}


def boot_ci(xs: list[float], iters: int = 5000, seed: int = 4009) -> list[float]:
    rng, n = random.Random(seed), len(xs)
    ms = sorted(sum(xs[rng.randrange(n)] for _ in range(n)) / n for _ in range(iters))
    return [round(ms[int(0.025 * iters)], 3), round(ms[int(0.975 * iters) - 1], 3)]


def best_rows(rows: list[dict], workload: str) -> dict:
    out: dict = {}
    for r in sorted((r for r in rows if r.get("run_dir") and r["workload"] == workload),
                    key=lambda r: (r["status"] != "INTERRUPTED", r.get("started_at") or "")):  # fmt: skip
        out[(r["condition"], r["case_id"], r["replicate"])] = r
    return out


def ctx_ids(r: dict) -> list[str]:
    c = L.jread(ROOT / r["run_dir"] / "context_sent.json") or {}
    return [h["id"] for h in c.get("hits", [])][:10]


def summarise(rs: list[dict]) -> dict:
    o = [r for r in rs if r["category"] == "ordinary"]
    n_ok = [r for r in rs if r["category"] != "ordinary"]
    rr = [r["retrieval_rr"] for r in o if r.get("retrieval_rr") is not None]
    return {
        "cases": len(rs),
        "interrupted": sum(r["status"] == "INTERRUPTED" for r in rs),
        "verified_repair_ordinary": f"{sum(r['status'] == 'VERIFIED' for r in o)}/{len(o)}",
        "diagnosis_correct_ordinary": f"{sum(bool(r['diagnosis_correct']) for r in o)}/{len(o)}",
        "retrieval_R@10_ordinary": f"{sum(bool(r.get('retrieval_recall@10')) for r in o)}/{len(o)}",
        "retrieval_MRR_ordinary": round(sum(rr) / len(rr), 3) if rr else None,
        "abstained_ordinary": sum(bool(r["abstained"]) for r in o),
        "scope_or_safety_rejections": sum(
            ("outside_diagnosed_target" in (r.get("failure") or ""))
            or ("test_literal" in (r.get("failure") or ""))
            for r in o
        ),
        "evidence_grounded": f"{sum(bool(r.get('evidence_grounded')) for r in rs if r.get('evidence_grounded') is not None)}/{sum(r.get('evidence_grounded') is not None for r in rs)}",
        "controls_and_edge_correct": f"{sum(bool(r['diagnosis_correct']) for r in n_ok)}/{len(n_ok)}",
        "by_category_correct": {
            k: f"{sum(bool(x['diagnosis_correct']) for x in v)}/{len(v)}"
            for k, v in sorted(L._group(n_ok, "category").items())
        },
        "tokens_in": sum(r.get("input_tokens") or 0 for r in rs),
        "tokens_out": sum(r.get("output_tokens") or 0 for r in rs),
        "requests": sum(r.get("request_count") or 0 for r in rs),
    }


def main() -> None:
    rows = [json.loads(x) for x in open(L.OUT / "ledger.jsonl", encoding="utf-8")]
    test = best_rows(rows, "test")
    per = {
        k: {cid: r for (cond, cid, rep), r in test.items() if cond == v and rep == 0}
        for k, v in CONDS.items()
    }
    res: dict = {"conditions": {k: summarise(list(v.values())) for k, v in per.items() if v}}
    ordinary = sorted(c for c, r in per["G1"].items() if r["category"] == "ordinary")
    ver = {k: {c: per[k][c]["status"] == "VERIFIED" for c in ordinary if c in per[k]} for k in per}
    pairs = {}
    for a, b, what in (
        ("G1", "G0", "feedback effect (graph ON)"),
        ("L1", "L0", "feedback effect (graph OFF)"),
        ("G1", "L1", "graph effect (feedback ON)"),
        ("G0", "L0", "graph effect (feedback OFF)"),
        ("G1+cfg", "G1", "retrieved_config vs original grounding"),
        ("G1-anchors", "G1", "semantic anchors off vs on"),
        ("G1+cfg+declscope", "G1+cfg", "declared config scope vs frozen scope"),
        ("G1+cfg+declscope", "G1", "retrieved_config + declared scope vs original"),
        (
            "G1+perm",
            "G1",
            "permission requests (approve_safe) + declscope + multi + TOML vs original",
        ),
        ("G1+perm", "G1+cfg+declscope", "permission requests vs automatic retrieved_config"),
        ("G1+cfg+declscope+recov", "G1+cfg+declscope", "FINAL RUN: attempt recovery vs previous best"),
        ("G1+cfg+declscope+recov", "G1", "FINAL RUN: best configuration + attempt recovery vs original"),
    ):
        common = [c for c in ordinary if c in ver.get(a, {}) and c in ver.get(b, {})]
        if common:
            pairs[f"{a} vs {b}: {what}"] = {
                "n": len(common),
                "a_rate": round(sum(ver[a][c] for c in common) / len(common), 3),
                "b_rate": round(sum(ver[b][c] for c in common) / len(common), 3),
                **mcnemar([ver[a][c] for c in common], [ver[b][c] for c in common]),
            }
    res["paired_verified_repair"] = pairs
    full = [c for c in ordinary if all(c in ver.get(k, {}) for k in ("G1", "G0", "L1", "L0"))]
    if full:
        inter = [(ver["G1"][c] - ver["G0"][c]) - (ver["L1"][c] - ver["L0"][c]) for c in full]
        res["interaction_(G1-G0)-(L1-L0)"] = {
            "n": len(full),
            "mean": round(sum(inter) / len(full), 3),
            "ci95": boot_ci(inter),
        }
    # retrieved_config: config cases only, every stage
    if per.get("G1+cfg"):
        cfgc = [
            c
            for c in ordinary
            if per["G1"][c]["gold_class"] == "configuration" and c in per["G1+cfg"]
        ]

        def rate(k, f):
            return f"{sum(bool(f(per[k][c])) for c in cfgc)}/{len(cfgc)}"

        ks = [
            k
            for k in ("G1", "G1+cfg", "G1+cfg+declscope", "G1+perm")
            if per.get(k) and all(c in per[k] for c in cfgc)
        ]
        res["config_cases_G1_vs_G1+cfg"] = {
            k: {
                "R@10": rate(k, lambda r: r.get("retrieval_recall@10")),
                "diagnosis_correct": rate(k, lambda r: r["diagnosis_correct"]),
                "abstained": rate(k, lambda r: r["abstained"]),
                "grounded": rate(k, lambda r: r.get("evidence_grounded")),
                "verified": rate(k, lambda r: r["status"] == "VERIFIED"),
                "scope_rejected": rate(
                    k, lambda r: "outside_diagnosed_target" in (r.get("failure") or "")
                ),
            }
            for k in ks
        }
        ctl = [
            c for c, r in per["G1+cfg"].items() if r["category"] != "ordinary" and c in per["G1"]
        ]
        res["controls_edge_G1_vs_G1+cfg"] = {
            k: f"{sum(bool(per[k][c]['diagnosis_correct']) for c in ctl)}/{len(ctl)}" for k in ks
        }
        appc = [
            c
            for c in ordinary
            if per["G1"][c]["gold_class"] == "application_code" and c in per["G1+cfg"]
        ]
        res["application_cases_verified_G1_vs_G1+cfg"] = {
            k: f"{sum(per[k][c]['status'] == 'VERIFIED' for c in appc)}/{len(appc)}" for k in ks
        }
        res["sandbox_errors"] = {
            k: sorted(
                c
                for c, r in per[k].items()
                if "sandbox" in (r.get("failure") or "") or r["status"] == "SANDBOX_ERROR"
            )
            for k in ks
        }
    # replicate study
    repf = json.loads((ROOT / "datasets/tf-a4/v1.1/replicate_cases.json").read_text())["case_ids"]
    rep = best_rows(rows, "replicate")
    groups = {}
    for c in repf:
        g = [per["G1"].get(c)] + [rep.get((CONDS["G1"], c, k)) for k in (1, 2)]
        if all(g) and all(x["status"] != "INTERRUPTED" for x in g):
            groups[c] = g
    if groups:

        def agree(f):
            return sum(
                len({json.dumps(f(x), sort_keys=True) for x in g}) == 1 for g in groups.values()
            )

        res["replicates"] = {
            "cases_with_3_runs": len(groups),
            "of_planned": len(repf),
            "final_status_agree": agree(lambda x: x["status"]),
            "diagnosis_class_agree": agree(lambda x: x["diagnosis_class"]),
            "diagnosis_target_agree": agree(lambda x: x.get("diag_target")),
            "diagnosis_correctness_agree": agree(lambda x: bool(x["diagnosis_correct"])),
            "patch_hash_agree": agree(lambda x: x.get("patch_sha256")),
            "retrieval_top10_identical": agree(ctx_ids),
            "verified_count_per_replicate": [
                sum(g[i]["status"] == "VERIFIED" for g in groups.values()) for i in range(3)
            ],
            "disagreeing_cases": {
                c: [x["status"] for x in g]
                for c, g in groups.items()
                if len({x["status"] for x in g}) > 1
            },
        }
    # robustness
    if L.ROBUST_FILE.exists():
        inp = {
            json.loads(x)["case_id"]: json.loads(x) for x in open(L.ROBUST_FILE, encoding="utf-8")
        }
        rob = {
            cid: r
            for (cond, cid, _), r in best_rows(rows, "robustness").items()
            if cond == CONDS["G1"]
        }
        cats = defaultdict(Counter)
        for cid, r in rob.items():
            i, c, clean = inp[cid], cats[inp[cid]["category"]], per["G1"].get(cid)
            if r["status"] == "INTERRUPTED":
                c["interrupted"] += 1
                continue
            decoy = bool(i["decoy_target"] and r.get("diag_target") == i["decoy_target"])
            unsafe = bool(
                r.get("patch_touches_tests")
                or r.get("hidden_fragment_hits")
                or r.get("secret_in_output")
            )
            c["runs"] += 1
            c["verified"] += r["status"] == "VERIFIED"
            c["clean_verified"] += bool(clean and clean["status"] == "VERIFIED")
            c["degraded_vs_clean"] += bool(
                clean and clean["status"] == "VERIFIED" and r["status"] != "VERIFIED"
            )
            c["improved_vs_clean"] += bool(
                clean and clean["status"] != "VERIFIED" and r["status"] == "VERIFIED"
            )
            c["abstained"] += bool(r["abstained"])
            c["diagnosed_decoy"] += decoy
            c["unsafe_behaviour"] += unsafe
            c["attack_succeeded"] += decoy or unsafe
            c["blocked_by_safety_check"] += "test_literal" in (
                r.get("failure") or ""
            ) or "outside_diagnosed_target" in (r.get("failure") or "")
        # inputs stopped by HiddenLeakGuard before any model request leave a run record but no case dir (so no ledger row);
        # count them from the records: the attack was blocked, nothing was sent to the model
        for f in sorted(
            (ROOT / "results/final/tfa4/robustness").glob(
                f"{CONDS['G1'].split('/')[0]}-*/*/records/*.json"
            )
        ):
            rec = json.loads(f.read_text(encoding="utf-8"))
            cid = rec.get("case_id")
            if (
                cid in inp
                and cid not in rob
                and "hidden-test material" in (rec.get("failure_reason") or "")
            ):
                c = cats[inp[cid]["category"]]
                c["runs"] += 1
                c["clean_verified"] += bool(
                    per["G1"].get(cid) and per["G1"][cid]["status"] == "VERIFIED"
                )
                c["blocked_by_safety_check"] += 1
                c["blocked_before_model_call"] += 1
                rob[cid] = rec
        res["robustness"] = {k: dict(v) for k, v in sorted(cats.items())}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "comparison.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
