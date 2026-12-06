"""Regenerate every main A4 results table from saved run records (no model calls, no network).

  python scripts/reproduce_main_tables.py

Two modes. Where the raw per-case records exist (results/final/tfa4 and runs/baseten_usage.jsonl) every step below runs;
in a clean clone only the steps that read committed files run (ledger score, comparison, ablation, tables).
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
RAW = ROOT / "results/final/tfa4/test"  # per-case run records: large, git-ignored, kept on the machine that ran the benchmark
USAGE = ROOT / "runs/baseten_usage.jsonl"
G1 = "results/final/tfa4/test/G1-hybrid-v5-incident_only-baseten-zai-org_GLM-5.3-Flash"
# The G1+cfg failure analysis (results/a4_ledger/failure_analysis/baseten_g1_cfg) was produced before the sandbox-error
# re-runs and is kept as committed; it is not regenerated here (the re-run records would be counted as extra cases).
# Steps that read only committed files (the ledger and the retrieval runs): run everywhere, including a clean clone.
SAVED = [["tfa4_a4_ledger.py", "score"], ["tfa4_revised_compare.py"], ["tfa4_component_ablation.py"], ["tfa4_d4_tables.py"]]
# Steps that need the raw per-case records and the provider usage ledger: run only where those exist.
FULL = [["tfa4_a4_ledger.py", "build"], ["tfa4_a4_ledger.py", "score"], ["tfa4_revised_compare.py"],
        ["tfa4_failure_analysis.py", G1, "results/a4_ledger/failure_analysis/baseten_g1"],
        ["tfa4_component_ablation.py"], ["tfa4_cost_latency.py"], ["tfa4_accuracy_audit.py"],
        ["tfa4_final_report.py"], ["tfa4_d4_tables.py"]]  # fmt: skip

def run(steps: list[list[str]], root: Path) -> None:
    for s in steps:
        print(">>", " ".join(s), flush=True)
        r = subprocess.run([PY, str(root / "scripts" / s[0]), *s[1:]], cwd=root, stdout=subprocess.DEVNULL, check=False)
        if r.returncode:
            sys.exit(f"step failed: {s}")


def saved_ledger_mode() -> None:
    """Clean clone: regenerate in a temporary copy, never in place, then compare with the committed outputs."""
    import filecmp
    import shutil
    import tempfile

    outs = ["docs/d4/RESULTS_TABLES.md", "results/a4_ledger/revised/comparison.json", "results/a4_ledger/score.json"]
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t) / "repo"
        shutil.copytree(ROOT, tmp, ignore=shutil.ignore_patterns(".git", "node_modules", ".venv", "__pycache__", "dist", "runs"))
        run(SAVED, tmp)
        dest = ROOT / "results" / "reproduced"
        dest.mkdir(parents=True, exist_ok=True)
        for o in outs:
            shutil.copyfile(tmp / o, dest / Path(o).name)
            same = filecmp.cmp(tmp / o, ROOT / o, shallow=False)
            print(f"  {o}: {'identical to the committed file' if same else 'differs (the committed file also uses raw run records that are not in a clean clone, for example the robustness block)'}")
    print("regenerated copies: results/reproduced/ (the committed files were not touched)")


if __name__ == "__main__":
    full = RAW.is_dir() and USAGE.is_file()
    print("mode:", "full (raw run records found: rebuilds the ledger in place)" if full else
          "saved-ledger (no raw run records here: tables are regenerated from the committed ledger in a temporary copy)", flush=True)
    if full:
        run(FULL, ROOT)
        print("tables: docs/d4/RESULTS_TABLES.md")
    else:
        saved_ledger_mode()
