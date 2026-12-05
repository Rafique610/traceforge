"""Recorded evidence bundles for TF-A4 cases (incident text + the logs as one item; reproduction steps,
stack-trace field and all gold/answer fields excluded), the same construction the dev pilot used
for runs/evidence_tfa4dev. lab_collect cannot collect the TF-A4 layout live (no meta.json).

  backend/.venv/Scripts/python.exe scripts/tfa4_evidence_bundles.py --split dev  --out runs/evidence_tfa4dev --check
  backend/.venv/Scripts/python.exe scripts/tfa4_evidence_bundles.py --split v1.1 --out runs/evidence_tfa4test
--check only compares with existing files (writes nothing). Existing files are never overwritten.
"""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from traceforge.contracts.evidence import EvidenceBundle, EvidenceItem


def bundle(case: dict) -> EvidenceBundle:
    svc = case["service"]
    logs = case.get("logs") or ""
    logs = chr(10).join(logs) if isinstance(logs, list) else str(logs)
    texts = [("issue", case["incident_text"])] + ([("log", logs)] if logs.strip() else [])
    items = [EvidenceItem(id=f"EV-{i:04d}", kind=k, service=svc, content=t,
                          sha256=hashlib.sha256(t.encode()).hexdigest())
             for i, (k, t) in enumerate(texts, 1)]  # fmt: skip
    return EvidenceBundle(incident_id=case["case_id"], base_sha=case["base_sha"],
                          compose_sha256="0" * 64, items=items)  # fmt: skip


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    out = ROOT / a.out
    man = ROOT / "datasets/manifests" / ("tf-a4-dev.json" if a.split == "dev" else "tf-a4-v1.1.json")
    ids = sorted(c["case_id"] for c in json.loads(man.read_text("utf-8")))
    cases = [ROOT / "datasets/cases" / i / "case.json" for i in ids]
    same = diff = new = 0
    for p in cases:
        case = json.loads(p.read_text("utf-8"))
        b = json.loads(bundle(case).model_dump_json())
        f = out / f"{case['case_id']}.json"
        if f.exists():
            ok = json.loads(f.read_text("utf-8")) == b
            same += ok
            diff += not ok
            if not ok:
                print("DIFFERS", f.name)
        elif not a.check:
            out.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(b, indent=1), "utf-8")
            new += 1
    print(f"{a.split}: {len(cases)} cases; identical {same}, differing {diff}, written {new}")


main()
