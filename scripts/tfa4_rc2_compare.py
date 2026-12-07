"""RC2 against every earlier condition on the same 106 ordinary test cases (no model call, no network).

    python scripts/tfa4_rc2_compare.py

Reads results/a4_ledger/ledger.jsonl (one run per case, replicate 0, test workload) and writes
results/a4_ledger/revised/rc2_comparisons.json: the RC2 row in the same shape as the other conditions
in comparison.json, and exact McNemar comparisons of RC2 with each earlier condition.

The p-values are descriptive only. RC2 was designed after looking at the failures of these same cases, it is one
run per case, and its nine fixes were not ablated, so they are not a test of a pre-specified hypothesis.
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import tfa4_revised_compare as RC

RC2 = f"G1/hybrid_declscope_toml_perm-approve_safe_rc2/v5/retrieved_config/{RC.MODEL}"
ORDER = (
    ("G1+cfg+declscope+recov", "frozen RC1 final run"),
    ("G1+cfg+declscope", "declared config scope"),
    ("G1+perm", "permission requests"),
    ("G1+cfg", "retrieved-config grounding"),
    ("G1", "original G1"),
    ("G0", "G0 (graph, no feedback)"),
    ("L1", "L1 (no graph, feedback)"),
    ("L0", "L0 (no graph, no feedback)"),
)


def main() -> None:
    rows = [
        json.loads(x)
        for x in (ROOT / "results/a4_ledger/ledger.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    test = RC.best_rows(rows, "test")

    def per(cond: str) -> dict:
        return {c: r for (cn, c, rep), r in test.items() if cn == cond and rep == 0}

    rc2 = per(RC2)
    ordinary = sorted(c for c, r in rc2.items() if r["category"] == "ordinary")
    assert len(ordinary) == 106 and len(rc2) == 132, (len(ordinary), len(rc2))
    out: dict = {
        "note": "Descriptive only: RC2 was designed from failures on these same cases, one run per case, nine fixes not ablated, so these are not tests of a pre-specified hypothesis.",
        "rc2": RC.summarise(list(rc2.values())),
        "paired": [],
    }
    a = [rc2[c]["status"] == "VERIFIED" for c in ordinary]
    for key, what in ORDER:
        other = per(RC.CONDS[key])
        b = [other[c]["status"] == "VERIFIED" for c in ordinary]
        out["paired"].append(
            {
                "comparison": f"RC2 vs {key}: {what}",
                "n": len(ordinary),
                "a_rate": round(sum(a) / len(a), 3),
                "b_rate": round(sum(b) / len(b), 3),
                **RC.mcnemar(a, b),
            }
        )
    dst = ROOT / "results/a4_ledger/revised/rc2_comparisons.json"
    dst.write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("wrote", dst)
    for p in out["paired"]:
        print(
            f"{p['comparison']:<60} {p['a_rate']:.3f} vs {p['b_rate']:.3f}  RC2-only {p['a_only']:>2}  other-only {p['b_only']:>2}  p={p['p_exact']}"
        )


if __name__ == "__main__":
    main()
