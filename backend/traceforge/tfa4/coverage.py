"""Design matrix and coverage check: `task case:coverage [-- --write] [-- --require-quotas]`.

Reads every `datasets/cases/*/case.json`. RULE problems (duplicates, reuse, broken pairs) always
fail. SHORTFALL lines (quotas, tag minimums) are expected while building and fail only with
`--require-quotas`. `--write` saves the design matrix and the assembled manifests.
"""

import argparse
import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from pydantic import ValidationError

from traceforge.contracts.tfa4_case import TAGS, TfA4Case
from traceforge.faultgen import lab_tree

BLOCK_MIN = {"L-code": 50, "L-config": 40, "L-mixed": 10, "C-runtime": 10, "C-abstain": 10}
TAG_MIN = {
    "vocabulary_mismatch": 25,
    "identifier_overlap": 25,
    "hidden_multi_file": 30,
    "indirect_dependency": 25,
    "misleading_comment": 15,
    "decoy_function": 15,
    "config_precedence": 30,
    "shared_utility": 15,
    "graph_leads_to_cause": 20,
    "graph_misleads": 15,
    "dynamic_relationship": 10,
    "test_link_toward": 10,
    "test_link_away": 10,
    "similar_symptom_pair": 20,  # 10 pairs
    "ambiguous_evidence": 15,
    "state_boundary_async": 15,
    "multiple_faults": 10,
    "semantic_similarity": 15,
    "misleading_semantic": 10,
    "insufficient_evidence": 10,
    "generic_error": 15,
    "combined_clues": 20,
}
DEV_SIZE, SERVICES_MIN, PAIRS_MIN = 20, 3, 10
MANIFESTS = {"test": "tf-a4-candidates.json", "dev": "tf-a4-dev.json"}  # the freeze makes -v1


def load_records(datasets: Path) -> tuple[list[TfA4Case], list[str]]:
    cases, problems = [], []
    for f in sorted((datasets / "cases").glob("*/case.json")):
        try:
            case = TfA4Case.model_validate_json(f.read_text("utf-8"))
        except ValidationError as e:
            why = "; ".join(f"{'.'.join(map(str, x['loc']))} {x['msg']}" for x in e.errors())
            problems.append(f"{f.parent.name}: invalid case.json: {why}")
            continue
        if case.case_id != f.parent.name:
            problems.append(f"{f.parent.name}: case_id {case.case_id!r} differs from the folder")
        cases.append(case)
    return cases, problems


def rule_problems(cases: list[TfA4Case]) -> list[str]:
    out = [f"duplicate case_id {c}" for c, n in Counter(x.case_id for x in cases).items() if n > 1]
    keys: dict[tuple, str] = {}
    mechanisms: dict[str, list[tuple[TfA4Case, str]]] = defaultdict(list)
    pairs: dict[str, list[TfA4Case]] = defaultdict(list)
    for c in cases:
        for f in c.faults:
            mech = " ".join(f.mechanism.lower().split())
            key = (c.service, f.path, f.target, mech)
            if key in keys:
                out.append(f"{c.case_id}: same root cause as {keys[key]} {key}")
            keys.setdefault(key, c.case_id)
            mechanisms[mech].append((c, c.service))
        if c.pair_id:
            pairs[c.pair_id].append(c)
    for mech, uses in mechanisms.items():
        final = [(c.case_id, s) for c, s in uses if c.split == "test"]
        ids = ", ".join(i for i, _ in final)
        if len(final) > 2:
            out.append(f"mechanism {mech!r} used {len(final)} times (max 2): {ids}")
        elif len(final) == 2 and final[0][1] == final[1][1]:
            out.append(f"mechanism {mech!r} used twice in one service: {ids}")
        if final and len(final) < len(uses):
            out.append(f"mechanism {mech!r} is used in both the dev set and the final set: {ids}")
    for pid, members in pairs.items():
        ids = ", ".join(c.case_id for c in members)
        if len(members) > 2:
            out.append(f"pair {pid!r} has {len(members)} members: {ids}")
        if len(members) == 2:
            a, b = members
            if a.split != b.split:
                out.append(f"pair {pid!r} crosses splits: {ids}")
            causes = [{(f.path, f.target) for f in c.faults} for c in members]
            if a.cause_class == b.cause_class and causes[0] and causes[0] == causes[1]:
                out.append(f"pair {pid!r} has the same gold cause: {ids}")
    return out


def shortfalls(cases: list[TfA4Case]) -> list[str]:
    final = [c for c in cases if c.split == "test"]
    blocks = Counter(c.block for c in final)
    tags = Counter(t for c in final for t in c.challenge_tags)
    services = Counter(c.service for c in final)
    pairs = sum(n == 2 for n in Counter(c.pair_id for c in final if c.pair_id).values())
    out = [f"block {b}: {blocks[b]}/{n}" for b, n in BLOCK_MIN.items() if blocks[b] < n]
    out += [f"tag {t}: {tags[t]}/{n}" for t, n in TAG_MIN.items() if tags[t] < n]
    if pairs < PAIRS_MIN:
        out.append(f"complete similar-symptom pairs: {pairs}/{PAIRS_MIN}")
    if len(services) < SERVICES_MIN:
        out.append(f"services: {len(services)}/{SERVICES_MIN}")
    out += [
        f"service {s} holds {n}/{len(final)} final cases (more than half)"
        for s, n in services.items()
        if n * 2 > len(final)
    ]
    dev = len(cases) - len(final)
    if dev < DEV_SIZE:
        out.append(f"dev set: {dev}/{DEV_SIZE}")
    return out


def write_outputs(cases: list[TfA4Case], datasets: Path) -> None:
    matrix = datasets / "tf-a4" / "design_matrix.csv"
    matrix.parent.mkdir(parents=True, exist_ok=True)
    with matrix.open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, lineterminator="\n")
        w.writerow(["case_id", "split", "block", "service", "builder", *TAGS])
        for c in cases:
            marks = [int(t in c.challenge_tags) for t in TAGS]
            w.writerow([c.case_id, c.split, c.block, c.service, c.builder, *marks])
    for split, name in MANIFESTS.items():
        rows = [c.model_dump(mode="json") for c in cases if c.split == split]
        target = datasets / "manifests" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((json.dumps(rows, indent=2) + "\n").encode("utf-8"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="traceforge.tfa4.coverage")
    ap.add_argument("--datasets", type=Path, default=lab_tree.datasets_dir())
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--require-quotas", action="store_true")
    args = ap.parse_args(argv)
    cases, problems = load_records(args.datasets)
    problems += rule_problems(cases)
    short = shortfalls(cases)
    final = [c for c in cases if c.split == "test"]
    print(f"cases: {len(final)} final candidates, {len(cases) - len(final)} dev")
    print("builders:", dict(Counter(c.builder for c in cases)) or "none")
    for line in problems:
        print(f"RULE      {line}")
    for line in short:
        print(f"SHORTFALL {line}")
    if args.write:
        if problems:
            print("not written: fix the RULE problems first")
        else:
            write_outputs(cases, args.datasets)
            print(f"written: tf-a4/design_matrix.csv, manifests/{', '.join(MANIFESTS.values())}")
    failed = bool(problems) or (args.require_quotas and bool(short))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
