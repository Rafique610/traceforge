"""Reviewer helper: recompute only the three bias scores of a case (no sandbox) into its review.json.

Run from backend/: .venv/Scripts/python.exe ../datasets/tf-a4/review/tools/scores.py <n> <id>...
"""

import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from review_case import DS, ROOT, git_apply, graph_distance, lexical_overlap, semantic  # noqa: E402

from traceforge.contracts.tfa4_case import TfA4Case  # noqa: E402
from traceforge.faultgen.generate import materialize  # noqa: E402

attempt = int(sys.argv[1])
for cid in sys.argv[2:]:
    case = TfA4Case.model_validate_json((DS / "cases" / cid / "case.json").read_bytes())
    work = Path(tempfile.mkdtemp(prefix="tf-review-"))
    try:
        tree = materialize("", work / "t", ROOT / "lab", case.service)
        git_apply(tree, (DS / "cases" / cid / "mutation.patch").read_text("utf-8"))
        visible = "\n".join([case.incident_text, case.logs, case.stack_trace, *case.reproduction_steps])
        rdir = DS / "reproducers" / cid
        repro = "\n".join(p.read_text("utf-8") for p in sorted(rdir.glob("test_*.py")))
        conf = (rdir / "conftest.py").read_text("utf-8") if (rdir / "conftest.py").is_file() else ""
        d, anchors, gold = graph_distance(case, tree, repro, visible, conf)
        f = DS / "tf-a4" / "review" / cid / f"attempt-{attempt}" / "review.json"
        rep = json.loads(f.read_text("utf-8"))
        rep |= {"lexical_overlap": lexical_overlap(case, visible), "graph_distance": d,
                "graph_anchors": anchors, "graph_gold_nodes": gold,
                "semantic_similarity": semantic(case, visible, tree)}  # fmt: skip
        f.write_text(json.dumps(rep, indent=2), "utf-8")
        print(cid, rep["lexical_overlap"], d, rep["semantic_similarity"], len(anchors))
    finally:
        shutil.rmtree(work, ignore_errors=True)
