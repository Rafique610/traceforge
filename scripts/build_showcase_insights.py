# ruff: noqa: E501
"""Build the read-only insight snapshots the UI shows (no model calls, no network).

Writes backend/traceforge/showcase_data/insights/{experiments,repository,demo_cases}.json from
committed result files, the frozen manifest, the showcase fixtures and the real code graph of lab/.
Every number is copied from a cited file; nothing is computed that the source files do not hold,
except file-level aggregation of graph edges and line counts.

  backend/.venv/Scripts/python.exe scripts/build_showcase_insights.py
"""

from __future__ import annotations

import json
import sys
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
OUT = ROOT / "backend/traceforge/showcase_data/insights"
FIX = ROOT / "backend/traceforge/showcase_data"


def jl(p: str):
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def frac(s: str) -> dict:
    a, b = (int(x) for x in s.split("/"))
    return {"n": a, "of": b, "rate": round(a / b, 3) if b else None}


def experiments() -> dict:
    cmp_ = jl("results/a4_ledger/revised/comparison.json")
    cost = jl("results/d4/cost_latency.json")
    ret = jl("results/a4_retrieval/v1.1/summary.json")
    abl = jl("results/a4_retrieval/v1.1/component_ablation_single.json")
    tax = jl("results/a4_ledger/failure_analysis/baseten_g1/taxonomy.json")
    labels = {
        "G1": "Graph + Feedback",
        "G0": "Graph, no feedback",
        "L1": "No graph, feedback",
        "L0": "No graph, no feedback",
        "G1+cfg": "G1 + retrieved-config grounding",
        "G1-anchors": "G1 without semantic anchors",
        "G1+cfg+declscope": "G1+cfg + declared config scope",
        "G1+cfg+declscope+recov": "FROZEN RC1 (6 Dec final run): G1+cfg+declscope + attempt recovery (retry after truncation, rejection feedback)",
        "G1+perm": "Permission requests (approve-safe policy) + declared scope + multi-target + TOML",
    }
    conds = []
    for k, v in cmp_["conditions"].items():
        c = v["controls_and_edge_correct"]
        conds.append({"id": k, "label": labels.get(k, k), "cases": v["cases"],
                      "verified": frac(v["verified_repair_ordinary"]), "diagnosis": frac(v["diagnosis_correct_ordinary"]),
                      "recall10": frac(v["retrieval_R@10_ordinary"]), "mrr": v["retrieval_MRR_ordinary"],
                      "abstained": v["abstained_ordinary"], "controls": None if c == "0/0" else frac(c),
                      "by_control": v.get("by_category_correct"), "tokens_in": v["tokens_in"], "tokens_out": v["tokens_out"], "requests": v["requests"]})  # fmt: skip
    paired = [{"comparison": k, **v} for k, v in cmp_["paired_verified_repair"].items()]
    rc2c = ROOT / "results/a4_ledger/revised/rc2_comparisons.json"  # scripts/tfa4_rc2_compare.py
    if rc2c.exists():
        x = json.loads(rc2c.read_text(encoding="utf-8"))
        v, c = x["rc2"], x["rc2"]["controls_and_edge_correct"]
        conds.append({"id": "RC2", "label": "RC2 (7 Dec, opt-in): RC1 setup + TOML graph + permission policy + nine repair fixes; one run, not held-out, fixes not ablated",
                      "cases": v["cases"], "verified": frac(v["verified_repair_ordinary"]), "diagnosis": frac(v["diagnosis_correct_ordinary"]),
                      "recall10": frac(v["retrieval_R@10_ordinary"]), "mrr": v["retrieval_MRR_ordinary"], "abstained": v["abstained_ordinary"],
                      "controls": frac(c), "by_control": v.get("by_category_correct"), "tokens_in": v["tokens_in"], "tokens_out": v["tokens_out"],
                      "requests": v["requests"]})  # fmt: skip
        paired += [{**p, "descriptive": True} for p in x["paired"]]
    retrieval = []
    for key, r in ret["runs"].items():
        m, cond = key.split("|")
        a = r["all"]
        retrieval.append({"method": m, "condition": cond, "r1": round(a["recall_any@1"]["mean"], 3), "r5": round(a["recall_any@5"]["mean"], 3),
                          "r10": round(a["recall_any@10"]["mean"], 3), "r10_ci": [round(x, 3) for x in a["recall_any@10"]["ci95"]],
                          "mrr": round(a["mrr"]["mean"], 3)})  # fmt: skip
    ablations = [{"arm": k, **v} for k, v in abl.items() if "|" in k]
    rq = cost["requests"]
    rc2 = None
    rc2_file = ROOT / "results/a4_ledger/revised/rc2_targeted.json"
    if rc2_file.exists():  # RC2 targeted evaluation (docs/d4/REPAIR_FORENSICS.md section 5)
        r = json.loads(rc2_file.read_text(encoding="utf-8"))
        rc2 = {k: r[k] for k in ("phase_a", "phase_b_verified_sample", "phase_b_controls", "paired_ordinary", "cost") if k in r}
        rc2["condition"] = r["condition_rc2"]
        rc2["noise_reference"] = r["noise_reference_prev_best_vs_final"]
        if "projection_not_measured" in r:
            rc2["projection_not_measured"] = r["projection_not_measured"]
        for k in ("full_rc2", "replicates_rc2", "dev_split_rc2"):
            if k in r:
                rc2[k] = {kk: vv for kk, vv in r[k].items() if kk not in ("per_case", "gained_vs_final")} if k != "full_rc2" else {kk: vv for kk, vv in r[k].items()}
        d6 = ROOT / "results/d6/round2/agreement_ruhan_rafique.json"
        if d6.exists():  # D6 round 2: two authors rated 15 outputs independently (docs/d4/D6_REVIEW.md)
            a = json.loads(d6.read_text(encoding="utf-8"))
            crit = ("correctness", "groundedness", "explanation_clarity", "patch_minimality_safety", "patch_correctness")
            rc2["d6_round2"] = {
                "outputs": a["trust"]["n"],
                "trust": {k: a["trust"][k] for k in ("n", "exact", "cohen_kappa", "bootstrap95")},
                "criteria": {k: {kk: a[k][kk] for kk in ("n", "exact", "within_1", "quadratic_weighted_kappa")} for k in crit},
                "note": "Two raters (Ruhan and Rafique, who are also the authors) scored 15 saved outputs independently; no model rating is involved. Small sample, wide intervals.",
            }
        rc2["note"] = "Earlier targeted phase (superseded by the full run above): the 39 cases the final run left unverified, plus a regression sample; one run per case. The 39 were selected because they failed once, so part of the gain is expected to be run-to-run variation. Not a full benchmark; the frozen final run (67/106) is unchanged."
        rc2["phase_a"] = {k: v for k, v in rc2["phase_a"].items() if k in ("cases", "after_verified", "gained", "gained_also_verified_in_an_earlier_condition", "gained_never_verified_before", "still_unverified")}
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "sources": ["results/a4_ledger/revised/comparison.json", "results/d4/cost_latency.json", "results/a4_retrieval/v1.1/summary.json",
                    "results/a4_retrieval/v1.1/component_ablation_single.json", "results/a4_ledger/failure_analysis/baseten_g1/taxonomy.json"],
        "model": "zai-org/GLM-5.3-Flash (Baseten), temperature 0", "dataset": "TF-A4 v1.1 test: 106 repairable faults + 26 control/edge cases",
        "rc2_targeted": rc2, "conditions": conds, "paired": paired, "interaction": cmp_["interaction_(G1-G0)-(L1-L0)"],
        "config_cases": cmp_["config_cases_G1_vs_G1+cfg"], "replicates": cmp_["replicates"], "robustness": cmp_["robustness"],
        "retrieval": retrieval, "ablations": ablations,
        "taxonomy": {"categories": tax["categories"], "funnel": tax["funnel_ordinary"], "strata": tax["verified_by_stratum"]},
        "cost": {"requests": rq["total"], "failure_rate": rq["failure_rate"], "p50_s": rq["latency_s_p50"], "p95_s": rq["latency_s_p95"],
                 "total_usd": rq["cost_usd_total_list_price"], "per_request_usd": rq["cost_usd_per_request_mean"], "fallback": rq["fallback_provider_used"]},
        "limitations": ["Human evaluation (D6) is small: two raters, who are also the authors, scored 15 outputs independently; intervals are wide.",
                        "End-to-end differences between G1, G0, L1 and L0 are not statistically significant (exact McNemar p >= 0.22).",
                        "Replicates: G1 on 20 cases x3 runs, and RC2 on the same 20 cases x3 runs.",
                        "All faults are injected into three lab services; one model was evaluated.",
                        "Retrieved-config grounding raised repairs but lowered control accuracy; it is not the default.",
                        "Frozen RC1 final run (6 Dec 2026): 67/106 (63.2%) verified. RC2 (opt-in, one run): 85/106 (80.2%), not a held-out estimate because the nine fixes were designed from failures on these same cases, and the fixes were not ablated individually. Controls unchanged at 16/26."],
    }  # fmt: skip


def repository() -> dict:
    from traceforge.codeintel import build_graph

    lab = ROOT / "lab"
    g = build_graph(lab, base_sha="snapshot", cache_dir=None)
    nx = g.nx
    files: dict[str, dict] = {}
    for p in sorted(lab.rglob("*")):
        if (
            p.is_file()
            and "__pycache__" not in p.parts
            and ".pytest_cache" not in p.parts
            and p.suffix
            in {".py", ".toml", ".yaml", ".yml", ".example", ".ini", ".cfg", ".md", ".txt", ".json"}
        ):
            rel = p.relative_to(ROOT).as_posix()
            files[rel] = {"path": rel, "lines": len(p.read_text(encoding="utf-8", errors="replace").splitlines()), "symbols": [],
                          "in_graph": False}  # fmt: skip
    node_file = {}
    for nid, d in nx.nodes(data=True):
        path = d.get("path")
        if not path:
            continue
        rel = f"lab/{path}"
        node_file[nid] = rel
        f = files.get(rel)
        if f is None:
            continue
        f["in_graph"] = True
        if d.get("kind") in {"function", "class", "method", "settings_field", "config_key", "test"}:
            f["symbols"].append(
                {
                    "id": nid,
                    "kind": d["kind"],
                    "name": d.get("name") or nid.split("::")[-1],
                    "start": d.get("start"),
                    "end": d.get("end"),
                }
            )
    agg: dict[tuple[str, str], dict] = defaultdict(lambda: defaultdict(int))
    sym_edges = []
    for u, v, d in nx.edges(data=True):
        if d.get("reverse") or d["type"] in {"defined_in"}:
            continue
        fu, fv = node_file.get(u), node_file.get(v)
        if fu and fv and fu != fv:
            agg[(fu, fv)][d["type"]] += 1
        if d["type"] in {"calls", "reads_config", "declares_config", "tests_covers"}:
            sym_edges.append(
                {"from": u, "to": v, "type": d["type"], "provenance": d.get("provenance")}
            )
    for f in files.values():
        f["symbols"].sort(key=lambda s: s["start"] or 0)
    try:
        measured = jl("results/d4/incremental_index.json")
    except FileNotFoundError:
        measured = None
    live = ROOT / "runs/bench_repos/embed_index/live"
    active = sorted(live.glob("*/*/ACTIVE.json"))
    idx = None
    if active:
        a = json.loads(active[-1].read_text(encoding="utf-8"))
        man = (
            json.loads(
                (active[-1].parent / "manifests" / Path(a["manifest"]).name).read_text(
                    encoding="utf-8"
                )
            )
            if a.get("manifest")
            else {}
        )
        idx = {"model": active[-1].parent.parent.name, "dims": int(active[-1].parent.name), "chunks": len(man.get("chunks", [])),
               "indexed_at": datetime.fromtimestamp(active[-1].stat().st_mtime, UTC).isoformat(timespec="seconds"), "commit": a.get("commit")}  # fmt: skip
    toml = [p for p in files if p.endswith(".toml")]
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "repository": "lab services (shop_api, billing, worker) used by TF-A4",
        "services": sorted({p.split("/")[1] for p in files if p.count("/") >= 2}),
        "graph_stats": {"nodes": nx.number_of_nodes(), "edges": sum(1 for *_, d in nx.edges(data=True) if not d.get("reverse")),
                        "python_files": g.stats["python_files"], "build_s": round(g.stats["total_seconds"], 3)},
        "files": list(files.values()),
        "file_edges": [{"from": a, "to": b, "types": dict(t)} for (a, b), t in sorted(agg.items())],
        "symbol_edges": sym_edges,
        "index": {"live": idx, "measured_incremental": measured,
                  "not_indexed": {"toml_files": toml, "note": "The code graph scans Python, Compose and .env files; TOML config files are not parsed into graph nodes."}},
    }  # fmt: skip


def demo_cases() -> list[dict]:
    man = {c["case_id"]: c for c in jl("datasets/manifests/tf-a4-v1.1.json")}
    out = []
    for f in sorted(FIX.glob("tfa4-*.json")):
        fx = json.loads(f.read_text(encoding="utf-8"))
        c = man[fx["case_id"]]
        key = f"traceforge-showcase/{fx['case_id']}/{fx['source_tag']}"
        d = fx.get("diagnosis") or {}
        out.append({
            "case_id": fx["case_id"], "incident_id": str(uuid.uuid5(uuid.NAMESPACE_URL, key)), "why": fx["why"],
            "service": c["service"], "title": c["incident_text"].split(". ")[0][:120], "incident_text": c["incident_text"],
            "logs": (c.get("logs") or [])[:6] if isinstance(c.get("logs"), list) else c.get("logs"),
            "stack_trace": c.get("stack_trace") or "", "difficulty": c.get("difficulty"), "challenge_tags": c.get("challenge_tags", []),
            "fault_family": c.get("fault_family"), "recorded": True, "run": {k: fx["run"].get(k) for k in ("condition", "provider", "model", "started_at", "tokens_in", "tokens_out", "latency_ms")},
            "outcome": (fx.get("repair") or {}).get("outcome"), "diagnosis_class": d.get("cause_class"),
            "ground_truth": {"cause_class": c["cause_class"], "gold_files": c["gold_files"],
                             "gold_symbols": [f"{s['path']}::{s['qualname']}" for s in c.get("gold_symbols", [])],
                             "gold_config_keys": c.get("gold_config_keys", []), "dependency_path": c.get("dependency_path") or [],
                             "distance": c.get("distance")},
        })  # fmt: skip
    return out


def hierarchy() -> dict:
    """Layered repository view (codeintel/hierarchy.py) of the real lab code graph, with TOML keys."""
    import os

    from traceforge.codeintel import build_graph
    from traceforge.codeintel.hierarchy import build_hierarchy

    prev = os.environ.get("TRACEFORGE_TOML_GRAPH")
    os.environ["TRACEFORGE_TOML_GRAPH"] = "on"  # the snapshot shows TOML keys; the frozen live path is unchanged
    try:
        g = build_graph(ROOT / "lab", base_sha="snapshot", cache_dir=None)
    finally:
        if prev is None:
            os.environ.pop("TRACEFORGE_TOML_GRAPH", None)
        else:
            os.environ["TRACEFORGE_TOML_GRAPH"] = prev
    h = build_hierarchy(g, "lab")
    h["path_prefix"] = "lab/"  # node paths are relative to the lab folder
    h["source"] = "code graph of the committed lab repository (no model, no run)"
    h["generated_at"] = datetime.now(UTC).isoformat(timespec="seconds")
    return h


def results() -> dict:
    """Every saved TF-A4 run row (results/a4_ledger/ledger.jsonl) per condition and case, as compact
    columns. Nothing is recomputed: each value is copied from the ledger. Later reruns of the same
    (condition, case, replicate, workload) replace earlier ones, as in tfa4_revised_compare.best_rows."""
    import collections

    rows = [json.loads(x) for x in (ROOT / "results/a4_ledger/ledger.jsonl").read_text("utf-8").splitlines() if x.strip()]
    best: dict = {}
    for r in sorted((r for r in rows if r.get("run_dir")), key=lambda r: (r["status"] != "INTERRUPTED", r.get("started_at") or "")):
        best[(r["condition"], r["case_id"], r["replicate"], r["workload"])] = r
    conds = sorted({k[0] for k in best})
    cols = ["case_id", "cond", "workload", "replicate", "category", "status", "failure", "diagnosis_correct", "diag_target",
            "diagnosis_class", "gold_class", "abstained", "patch_generated", "reproducer_passed", "visible_passed", "hidden_passed",
            "regression_passed", "retrieval_rank", "retrieval_recall@10", "retrieval_rr", "attempts", "input_tokens", "output_tokens",
            "latency_ms", "request_count", "started_at"]  # fmt: skip
    out_rows = [[r["case_id"], conds.index(r["condition"])] + [r.get(c) for c in cols[2:]] for r in best.values()]
    out_rows.sort(key=lambda x: (x[1], x[2], x[0], x[3]))
    cases = {}
    for cid in sorted({k[1] for k in best}):
        f = ROOT / "datasets/cases" / cid / "case.json"
        if f.is_file():
            c = json.loads(f.read_text("utf-8"))
            cases[cid] = {k: c.get(k) for k in ("service", "cause_class", "challenge_tags", "gold_files", "symptom") if c.get(k) is not None}
    summary = collections.defaultdict(lambda: collections.Counter())
    for k, r in best.items():
        summary[(k[0], k[3])][r["status"]] += 1
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "source": "results/a4_ledger/ledger.jsonl (saved runs; no model call, nothing recomputed)",
        "columns": cols, "conditions": conds, "rows": out_rows, "cases": cases,
        "counts": [{"cond": conds.index(c), "workload": w, "by_status": dict(v)} for (c, w), v in sorted(summary.items())],
        "ledger_rows": len(rows), "kept_rows": len(best),
    }  # fmt: skip


def settings() -> dict:
    """Frozen configuration, read from the code itself (no copies typed by hand)."""
    from traceforge.agent import diagnose, patch
    from traceforge.evaluation.fingerprint import code_fingerprint
    from traceforge.repair import loop
    from traceforge.retrieval import context_budget
    from traceforge.retrieval_next import live

    f = live.FROZEN
    fp = code_fingerprint()
    return {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "retrieval": {"weights": f.w, "files": f.files, "off_service": f.off_service, "pool": live.POOL,
                      "semantic_anchors": live.SEM_ANCHORS, "semantic_hops": live.SEM_HOPS, "evidence_hops": live.EV_HOPS,
                      "embedding_model": "jina-embeddings-v2-base-code via local Ollama",
                      "query_kinds": list(live.SEM_KINDS), "context_reserve": context_budget.RESERVE_FRACTION,
                      "max_excerpt_lines": context_budget.MAX_EXCERPT_LINES, "source": "backend/traceforge/retrieval_next/live.py"},
        "diagnosis": {"tool_budget": diagnose.TOOL_BUDGET_V5, "max_rejected": diagnose.MAX_REJECTED, "source": "backend/traceforge/agent/diagnose.py"},
        "patch": {"max_attempts": loop.MAX_ATTEMPTS, "max_output_tokens": patch.PATCH_MAX_OUTPUT_TOKENS, "source": "backend/traceforge/agent/patch.py, repair/loop.py"},
        "fingerprint": {"sha256": fp["sha256"], "files": len(fp["files"]),
                        "rc1": "ee3d8d873a6e939451650d031a919799138e621859f79bdd91994af3f6456b51"},
        "opt_in": [{"env": "TRACEFORGE_CONFIG_SCOPE=declared", "what": "layered-config scope rule", "status": "unit-tested, not evaluated end to end"},
                   {"env": "--grounding retrieved", "what": "retrieved_config grounding", "status": "evaluated: 59/106 verified, controls 11/26; not default"}],
    }  # fmt: skip


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in (
        ("experiments", experiments),
        ("hierarchy", hierarchy),
        ("repository", repository),
        ("results", results),
        ("demo_cases", demo_cases),
        ("settings", settings),
    ):
        (OUT / f"{name}.json").write_text(json.dumps(fn(), indent=None if name == "results" else 1, separators=(",", ":") if name == "results" else None), encoding="utf-8")
        print("wrote", OUT / f"{name}.json")
