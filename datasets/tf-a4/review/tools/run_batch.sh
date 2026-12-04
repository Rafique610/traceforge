#!/usr/bin/env bash
# Reviewer helper: for each case id, run the builder tool (verify) and the independent re-run,
# saving raw output under datasets/tf-a4/review/<id>/attempt-<n>/. Usage: run_batch.sh <n> <id>...
set -u
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
cd "$(dirname "$0")/../../../../backend"
attempt=$1; shift
one() {
  id=$1; out=../datasets/tf-a4/review/$id/attempt-$attempt; mkdir -p "$out"
  .venv/Scripts/python.exe -m traceforge.tfa4.verify "$id" --json "$out/verify.json" > "$out/verify.txt" 2>&1
  echo "verify exit=$?" >> "$out/verify.txt"
  .venv/Scripts/python.exe ../datasets/tf-a4/review/tools/review_case.py "$id" "$attempt" > "$out/run.txt" 2>&1
  echo "review exit=$?" >> "$out/run.txt"
  echo "$id done: $(tail -1 "$out/verify.txt") | $(tail -1 "$out/run.txt")"
}
export -f one; export attempt
printf '%s\n' "$@" | xargs -P "${PAR:-2}" -I{} bash -c 'one {}'
