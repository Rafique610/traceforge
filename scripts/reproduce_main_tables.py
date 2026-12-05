# ruff: noqa: E501
"""Regenerate every main A4 results table from saved run records (no model calls, no network).

  python scripts/reproduce_main_tables.py

Steps (all deterministic, read-only on run records):
  1. tfa4_a4_ledger.py build + score        -> results/a4_ledger/{ledger.jsonl, score.json}
  2. tfa4_revised_compare.py                -> results/a4_ledger/revised/comparison.json   (2x2, G1+cfg, replicates, robustness)
  3. tfa4_failure_analysis.py               -> results/a4_ledger/failure_analysis/...       (earliest failing stage)
  4. tfa4_component_ablation.py             -> results/a4_retrieval/v1.1/component_ablation_single.json
  5. tfa4_cost_latency.py                   -> results/d4/cost_latency.json
  6. tfa4_d4_tables.py                      -> docs/d4/RESULTS_TABLES.md (the tables used in the paper)
Retrieval baselines (BM25 / embedding / graph / hybrid, conditions A and B) are recomputed by
`python scripts/tfa4_score.py` from results/a4_retrieval/v1.1/runs (see results/a4_retrieval/ANALYSIS.md).
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = sys.executable
STEPS = [["tfa4_a4_ledger.py", "build"], ["tfa4_a4_ledger.py", "score"], ["tfa4_revised_compare.py"],
         ["tfa4_failure_analysis.py", "results/final/tfa4/test/G1-hybrid-v5-incident_only-baseten-zai-org_GLM-5.3-Flash", "results/a4_ledger/failure_analysis/baseten_g1"],
         ["tfa4_failure_analysis.py", "results/final/tfa4/test/G1-hybrid-v5-retrieved_config-baseten-zai-org_GLM-5.3-Flash", "results/a4_ledger/failure_analysis/baseten_g1_cfg"], ["tfa4_component_ablation.py"], ["tfa4_cost_latency.py"], ["tfa4_d4_tables.py"]]

if __name__ == "__main__":
    for s in STEPS:
        print(">>", " ".join(s), flush=True)
        r = subprocess.run([PY, str(ROOT / "scripts" / s[0]), *s[1:]], cwd=ROOT, stdout=subprocess.DEVNULL)
        if r.returncode:
            sys.exit(f"step failed: {s}")
    print("tables: docs/d4/RESULTS_TABLES.md")
