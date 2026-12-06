# ruff: noqa: E501
"""RC2 targeted evaluation: before/after comparison from saved records (no model call, no network).

  python scripts/tfa4_rc2_report.py   -> results/a4_ledger/revised/rc2_targeted.json

Compares the RC2 condition (G1 + retrieved config + declared scope + TOML graph + permission policy
approve_safe + repair_v2) against the frozen final run (RC1 + attempt recovery) on the SAME cases:
  phase A: the 39 ordinary cases the final run left unverified (selected BEFORE the RC2 run);
  phase B: a fixed, evenly spaced sample of previously verified ordinary cases + an evenly spaced
           subset of the controls (regression check). Neither is a full benchmark.
The RC2 condition ran each case once. Nothing here reads hidden tests or gold labels beyond what the
ledger already holds (`diagnosis_correct`).
"""

from __future__ import annotations

import glob
import json
import math
import os
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_revised_compare as RC  # noqa: E402

RC2 = "G1/hybrid_declscope_toml_perm-approve_safe_rc2/v5/retrieved_config/baseten:zai-org/GLM-5.3-Flash"
OUT = ROOT / "results/a4_ledger/revised/rc2_targeted.json"
SCRATCH = Path(os.environ.get("TF_SCRATCH", ""))


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(c - h, 3), round(c + h, 3))


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    return round(min(1.0, 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2**n), 4)


def cost(run_dir: str) -> tuple[int, int, int]:
    req = tin = tout = 0
    for f in glob.glob(str(ROOT / run_dir / "requests.jsonl")):
        for line in open(f, encoding="utf-8"):
            if line.strip():
                r = json.loads(line)
                req, tin, tout = req + 1, tin + r["tokens_in"], tout + r["tokens_out"]
    return req, tin, tout


def events(run_dir: str) -> list[str]:
    try:
        r = json.loads((ROOT / run_dir / "repair_v2.json").read_text("utf-8"))
    except (OSError, ValueError):
        return []
    return [e["kind"] for e in r.get("events", [])]


def main() -> None:
    rows = [
        json.loads(x)
        for x in open(ROOT / "results/a4_ledger/ledger.jsonl", encoding="utf-8")
    ]
    test = RC.best_rows(rows, "test")
    final_cond = RC.CONDS["G1+cfg+declscope+recov"]
    before = {
        c: r for (cond, c, rep), r in test.items() if cond == final_cond and rep == 0
    }
    after = {c: r for (cond, c, rep), r in test.items() if cond == RC2 and rep == 0}
    earlier = {
        k: {
            c: r
            for (cond, c, rep), r in test.items()
            if cond == RC.CONDS[k] and rep == 0
        }
        for k in ("G1", "G1+cfg+declscope", "G1+perm")
    }
    sel = json.loads((SCRATCH / "phaseB.json").read_text("utf-8")) if SCRATCH else {}
    forensic = json.loads(
        (ROOT / "results/a4_ledger/revised/repair_forensics.json").read_text("utf-8")
    )
    phase_a = sorted(c for v in forensic["categories"].values() for c in v)
    sample, controls = sel.get("sample", []), sel.get("controls", [])
    if not sample:  # reproducible without the scratch file: the rule that built it
        ver = sorted(
            c for c, v in forensic["per_case"].items() if v["cat"] == "verified"
        )
        sample = [ver[int(i * len(ver) / 24)] for i in range(24)]
        ctl = sorted(c for c, r in before.items() if r["category"] != "ordinary")
        controls = [ctl[int(i * len(ctl) / 17)] for i in range(17)]

    def ver(r: dict | None) -> bool:
        return bool(r) and r["status"] == "VERIFIED"

    out: dict = {
        "condition_rc2": RC2,
        "condition_before": final_cond,
        "runs": "one run per case",
    }
    a_done = [c for c in phase_a if c in after]
    gained = sorted(c for c in a_done if ver(after[c]))
    out["phase_a"] = {
        "cases": len(phase_a),
        "completed": len(a_done),
        "before_verified": 0,
        "after_verified": len(gained),
        "gained": gained,
        "gained_also_verified_in_an_earlier_condition": sorted(
            c for c in gained if any(ver(earlier[k].get(c)) for k in earlier)
        ),
        "gained_never_verified_before": sorted(
            c for c in gained if not any(ver(earlier[k].get(c)) for k in earlier)
        ),
        "still_unverified": {
            c: (after[c].get("failure") or after[c]["status"])
            for c in a_done
            if c not in gained
        },
        "diagnosis_correct_before": sum(
            bool(before[c]["diagnosis_correct"]) for c in a_done
        ),
        "diagnosis_correct_after": sum(
            bool(after[c]["diagnosis_correct"]) for c in a_done
        ),
    }
    b_done = [c for c in sample if c in after]
    lost = sorted(c for c in b_done if not ver(after[c]))
    out["phase_b_verified_sample"] = {
        "cases": len(sample),
        "completed": len(b_done),
        "before_verified": len(b_done),
        "after_verified": len(b_done) - len(lost),
        "lost": lost,
        "lost_reason": {
            c: (after[c].get("failure") or after[c]["status"]) for c in lost
        },
        "lost_fraction": round(len(lost) / len(b_done), 3) if b_done else None,
        "lost_fraction_95ci": wilson(len(lost), len(b_done)),
    }
    c_done = [c for c in controls if c in after]
    ok_b = sum(bool(before[c]["diagnosis_correct"]) for c in c_done)
    ok_a = sum(bool(after[c]["diagnosis_correct"]) for c in c_done)
    out["phase_b_controls"] = {
        "cases": len(controls),
        "completed": len(c_done),
        "correct_before": ok_b,
        "correct_after": ok_a,
        "changed": {
            c: {
                "before": bool(before[c]["diagnosis_correct"]),
                "after": bool(after[c]["diagnosis_correct"]),
                "after_failure": after[c].get("failure"),
            }
            for c in c_done
            if bool(before[c]["diagnosis_correct"])
            != bool(after[c]["diagnosis_correct"])
        },
    }
    # paired ordinary comparison on every ordinary case the RC2 run touched (A + B sample)
    both = a_done + b_done
    b_only = sum(ver(after[c]) and not ver(before[c]) for c in both)
    c_only = sum(ver(before[c]) and not ver(after[c]) for c in both)
    out["paired_ordinary"] = {
        "cases": len(both),
        "gained": b_only,
        "lost": c_only,
        "exact_mcnemar_p_descriptive_only": mcnemar_exact(b_only, c_only),
        "note": "descriptive only: the 39 phase-A cases were selected because they failed in the previous run, so this cohort is not a random sample and the p-value is not valid inference",
    }
    # reference noise: previous best vs final run on all 106 (same code family, different runs)
    prev = earlier["G1+cfg+declscope"]
    o106 = [c for c, r in before.items() if r["category"] == "ordinary"]
    out["noise_reference_prev_best_vs_final"] = {
        "gained": sum(ver(before[c]) and not ver(prev.get(c)) for c in o106),
        "lost": sum(ver(prev.get(c)) and not ver(before[c]) for c in o106),
        "unverified_in_prev_best_that_verified_in_final": sum(
            not ver(prev.get(c)) for c in o106 if ver(before[c])
        ),
        "unverified_in_prev_best": sum(not ver(prev.get(c)) for c in o106),
    }
    n_unv = out["noise_reference_prev_best_vs_final"]["unverified_in_prev_best"]
    flip = out["noise_reference_prev_best_vs_final"][
        "unverified_in_prev_best_that_verified_in_final"
    ]
    out["noise_reference_prev_best_vs_final"]["flip_rate_unverified_to_verified"] = (
        round(flip / n_unv, 3) if n_unv else None
    )
    out["noise_reference_prev_best_vs_final"]["expected_flips_in_39_by_that_rate"] = (
        round(39 * flip / n_unv, 1) if n_unv else None
    )
    # projection (NOT a measurement): final-run total adjusted by the measured gains and the sampled loss rate
    if b_done:
        lo, hi = out["phase_b_verified_sample"]["lost_fraction_95ci"]
        base = 67
        g = len(gained)
        pt = base - round(base * len(lost) / len(b_done)) + g
        out["projection_not_measured"] = {
            "formula": "67 - 67*(lost_in_sample/sample) + gained_in_phase_a",
            "point": pt,
            "noise_adjusted_point": pt
            - round(
                out["noise_reference_prev_best_vs_final"][
                    "expected_flips_in_39_by_that_rate"
                ]
                or 0
            ),
            "noise_adjustment": "subtracts the number of unverified cases expected to verify by chance on a re-run (rate measured between the previous best run and the final run)",
            "range_using_95ci_of_loss_rate": [
                round(base - base * hi + g),
                round(base - base * lo + g),
            ],
            "note": "extrapolates a 24-case sample to 67 verified cases; the 39 phase-A cases were chosen because they failed once, so part of the gain is expected regression to the mean; one run per case; NOT a full benchmark",
        }
    reqs = [cost(after[c]["run_dir"]) for c in after]
    out["cost"] = {
        "cases_run": len(after),
        "requests": sum(x[0] for x in reqs),
        "input_tokens": sum(x[1] for x in reqs),
        "output_tokens": sum(x[2] for x in reqs),
        "list_price_usd": round(
            sum(x[1] for x in reqs) * 0.15e-6 + sum(x[2] for x in reqs) * 0.5e-6, 4
        ),
    }
    ev = Counter(k for c in after for k in set(events(after[c]["run_dir"])))
    out["mechanisms_fired_cases"] = dict(ev)
    out["final_outcome_by_case"] = {
        c: {
            "before": before[c]["status"],
            "after": after[c]["status"],
            "after_failure": after[c].get("failure"),
        }
        for c in sorted(after)
    }
    # full RC2 coverage: every test-split case now has an RC2 row (second run session completed the rest)
    ordc = [c for c in after if after[c]["category"] == "ordinary"]
    ctl_all = [c for c in after if after[c]["category"] != "ordinary"]
    fv = [c for c in ordc if ver(after[c])]
    out["full_rc2"] = {
        "cases": len(after),
        "ordinary": len(ordc),
        "ordinary_verified": len(fv),
        "ordinary_verified_final_run_rc1": sum(ver(before[c]) for c in ordc),
        "gained_vs_final": sorted(
            c for c in ordc if ver(after[c]) and not ver(before[c])
        ),
        "lost_vs_final": sorted(
            c for c in ordc if ver(before[c]) and not ver(after[c])
        ),
        "exact_mcnemar_p_descriptive_only": mcnemar_exact(
            sum(ver(after[c]) and not ver(before[c]) for c in ordc),
            sum(ver(before[c]) and not ver(after[c]) for c in ordc),
        ),
        "wilson95_verified_fraction": wilson(len(fv), len(ordc)),
        "diagnosis_correct_ordinary": sum(
            bool(after[c]["diagnosis_correct"]) for c in ordc
        ),
        "controls": len(ctl_all),
        "controls_diagnosis_correct": sum(
            bool(after[c]["diagnosis_correct"]) for c in ctl_all
        ),
        "controls_diagnosis_correct_final_run": sum(
            bool(before[c]["diagnosis_correct"]) for c in ctl_all
        ),
        "status_ordinary": dict(Counter(after[c]["status"] for c in ordc)),
        "caveat": "one run per case; the nine fixes were designed from failures observed on these same test-split cases, so this is NOT a held-out estimate; fixes not ablated; the frozen RC1 result (67/106) is unchanged",
    }
    # run-to-run variation under RC2: the stratified replicate cases, 3 runs each (test rep 0 + replicate reps 1 and 2)
    rep_rows = RC.best_rows(rows, "replicate")
    rep = {(c, r): x for (cond, c, r), x in rep_rows.items() if cond == RC2}
    rcases = sorted({c for c, _ in rep})
    full = [c for c in rcases if all((c, r) in rep for r in (1, 2)) and c in after]
    ordr = [c for c in full if after[c]["category"] == "ordinary"]
    per_run = {k: sum(ver(after[c] if k == 0 else rep[(c, k)]) for c in ordr) for k in (0, 1, 2)}
    cnt = Counter(sum(ver(after[c] if k == 0 else rep[(c, k)]) for k in (0, 1, 2)) for c in ordr)
    out["replicates_rc2"] = {
        "cases_with_three_runs": len(full), "ordinary_cases": len(ordr), "verified_per_run": per_run,
        "cases_verified_in_3_of_3": cnt.get(3, 0), "in_2_of_3": cnt.get(2, 0), "in_1_of_3": cnt.get(1, 0), "in_0_of_3": cnt.get(0, 0),
        "cases_changing_status_between_runs": cnt.get(1, 0) + cnt.get(2, 0),
        "note": "same condition, same cases, three independent runs; shows how much one run moves",
    }
    # dev split (pilot) under RC2: cases the nine fixes were not designed from (dev incidents were not part of the forensic analysis)
    pil = {c: x for (cond, c, r), x in RC.best_rows(rows, "pilot").items() if cond == RC2 and r == 0}
    po = [c for c in pil if pil[c]["category"] == "ordinary"]
    out["dev_split_rc2"] = {
        "cases": len(pil), "ordinary": len(po), "ordinary_verified": sum(ver(pil[c]) for c in po),
        "controls": len(pil) - len(po), "controls_diagnosis_correct": sum(bool(pil[c]["diagnosis_correct"]) for c in pil if c not in po),
        "per_case": {c: pil[c]["status"] for c in sorted(pil)},
        "note": "12 development incidents; the nine fixes were derived from test-split failures, so these are cases the forensic analysis did not use; small sample",
    }
    OUT.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(
        json.dumps(
            {k: v for k, v in out.items() if k != "final_outcome_by_case"}, indent=1
        )
    )


if __name__ == "__main__":
    main()
