#!/usr/bin/env bash
# Resume the TF-A4 dev pilot (dev-02, dev-03, dev-07, dev-14) on ONE owner-authorized BeatAPI
# account, sequentially. Same configuration as the pilot3 runs (hybrid retrieval, pipeline v5,
# condition G1, recorded evidence, glm-5.3-flash-free, reasoning effort low). New run ids
# (pilot4-*), so earlier outputs are never overwritten. Stops at the first case that fails.
#
# Preconditions, all set by the OWNER only after BeatAPI explicitly authorizes resumption:
#   .cache/beatapi_AUTHORIZED.json  {"account","authorized_by","beatapi_clearance_ref"}
#   .cache/beatapi_PAUSE removed     (the script never removes it)
#   no hard-stop file for that account
# Usage (from repo root): scripts/tfa4_pilot_resume.sh worker_N
set -euo pipefail
ACC="${1:?usage: $0 worker_N}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT/backend"
PY=.venv/Scripts/python.exe; [ -x "$PY" ] || PY=.venv/bin/python
"$PY" - "$ACC" <<'PYEOF'
import sys
from traceforge.agent import beatapi as b
acc = sys.argv[1]
problems = []
if b.paused(): problems.append("global pause is still on (.cache/beatapi_PAUSE)")
if b.authorized_account() != acc: problems.append(f"{acc} is not the owner-authorized account")
if b.hard_stopped(acc): problems.append(f"{acc} has a hard-stop record")
if problems:
    sys.exit("refusing to start: " + "; ".join(problems))
print(f"preconditions ok for {acc}; requests today so far: {b.requests_today(acc)}")
PYEOF
export TRACEFORGE_RETRIEVAL=hybrid TRACEFORGE_LLM_REASONING_EFFORT=low
mkdir -p ../runs/tfa4_pilot
for CASE in tfa4-dev-02 tfa4-dev-03 tfa4-dev-07 tfa4-dev-14; do
  RID="pilot4-$CASE"
  if [ -f "../results/development/tfa4-pilot-hybrid/$RID/cases/$CASE.r0/run_meta.json" ]; then
    echo "$CASE: already complete ($RID); skipped"; continue
  fi
  echo "$CASE: running as $RID on $ACC"
  if ! "$PY" -m traceforge.evaluation.runner --manifest ../datasets/manifests/tf-a4-dev.json \
      --condition G1 --split dev --run-id "$RID" --real --pipeline v5 \
      --evidence-dir ../runs/evidence_tfa4dev --provider beatapi --model glm-5.3-flash-free \
      --beatapi-account "$ACC" --case-ids "$CASE" --out ../results/development/tfa4-pilot-hybrid \
      > "../runs/tfa4_pilot/$RID.log" 2>&1; then
    echo "$CASE: runner failed; stopping (see runs/tfa4_pilot/$RID.log)"; exit 1
  fi
  if grep -q "provider outage" "../runs/tfa4_pilot/$RID.log"; then
    echo "$CASE: provider error; stopping, remaining cases left pending"; exit 1
  fi
  tail -1 "../runs/tfa4_pilot/$RID.log"
done
