# ruff: noqa: E501
"""Compose TF-A4-v1.1 (v1 stays frozen and untouched).

v1.1 = the 100 v1 fault records (tag corrections applied by measured rules, logged before/after)
     + the v1.1 additions that passed `task case:verify` (datasets/tf-a4/v1.1/verify/<id>.json)
     - the 20 v1 controls (replaced by the rebuilt controls).
Writes datasets/manifests/tf-a4-v1.1.json, .sha256, .freeze.json, datasets/tf-a4/v1.1/tag_corrections.json.
Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_v11_manifest.py [--freeze]
"""

import collections
import datetime as dt
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import numpy as np

from traceforge.codeintel import build_graph
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.index.embedder import OllamaEmbedder
from traceforge.retrieval.corpus import build_corpus
from traceforge.retrieval_bench.a4_gold import condition_query, resolve_gold

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
V11 = DS / "tf-a4" / "v1.1"
STOP = set("a an the of to in on for and or is are was be by at it as with from this that not no get set def self return none true false test s".split())
SEM_HIGH = 0.40
# test_link_away needs judgement (synonyms defeat token rules): only the cases whose failing visible
# tests were read and recorded in datasets/tf-a4/v1.1_proposals.md
REVIEWED_AWAY = {"tfa4-091", "tfa4-092", "tfa4-093", "tfa4-094", "tfa4-095"}


def toks(s: str) -> set[str]:
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    return {t for t in re.split(r"[^a-z0-9]+", s.lower()) if t and t not in STOP}


def measured_tags(c: TfA4Case, corpus, df, emb) -> tuple[set, set, dict]:
    """(add, remove, evidence) from the B query (incident + logs) and the captured test output."""
    q = condition_query(c, "B")
    gold, _ = resolve_gold(c, corpus)
    gt = set()
    for g in gold:
        gt |= toks(corpus.by_hit[g].name)
    for s in c.gold_symbols:
        gt |= toks(s.qualname)
    for k in c.gold_config_keys:
        gt |= toks(k.split(".", 1)[-1])
    shared = gt & toks(q)
    rare = {t for t in shared if df[c.service][t] <= 3}
    v = emb.embed([q, *[corpus.by_hit[g].text[:2000] for g in sorted(gold)]])
    cos = float(np.max(v[1:] @ v[0]))
    sym = json.loads((DS / "tf-a4/retrieval/symptoms" / f"{c.case_id}.json").read_text("utf-8"))
    vis = [it["test_id"] for it in sym["items"] if it["suite"] == "visible"]
    gold_stems = {Path(f).stem for f in c.gold_files} | gt
    away = bool(vis) and not any(toks(t) & gold_stems for t in vis)
    add, rm = set(), set()
    if not shared:
        add.add("vocabulary_mismatch")
    if rare:
        add.add("identifier_overlap")
        rm.add("vocabulary_mismatch")
    if not shared:
        rm.add("identifier_overlap")
    if cos >= SEM_HIGH and not shared:
        add.add("semantic_similarity")
    if c.case_id in REVIEWED_AWAY and away:
        add.add("test_link_away")
    ev = {"shared_gold_tokens": sorted(shared), "rare": sorted(rare), "cosine_B": round(cos, 3), "failing_visible": vis[:6]}
    return add, rm, ev


def main(freeze: bool) -> None:
    tree = materialize("", Path(tempfile.mkdtemp()) / "t", ROOT / "lab", "billing")
    corpus = build_corpus(build_graph(tree, base_sha="v11", cache_dir=None))
    df = collections.defaultdict(collections.Counter)
    for ch in corpus.chunks:
        if ch.kind != "test" and ch.path.startswith("lab/"):
            df[ch.path.split("/")[1]].update(toks(ch.name))
    emb = OllamaEmbedder()
    v1 = json.loads((DS / "manifests" / "tf-a4-v1.json").read_text("utf-8"))
    entries, log = [], []
    for e in v1:
        c = TfA4Case.model_validate(e)
        if c.cause_class not in ("configuration", "application_code"):
            continue  # v1 controls are replaced in v1.1
        add, rm, ev = measured_tags(c, corpus, df, emb)
        tags = [t for t in c.challenge_tags if t not in rm] + sorted(add - set(c.challenge_tags))
        if len(tags) < 2:
            tags = c.challenge_tags  # the contract needs two tags; keep the record as built
        if tags != c.challenge_tags:
            log.append({"case_id": c.case_id, "before": c.challenge_tags, "after": tags, "evidence": ev})
        TfA4Case.model_validate(e | {"challenge_tags": tags})
        entries.append(e | {"challenge_tags": tags})
    added, rejected = [], []
    for cid in (V11 / "built.txt").read_text().split():
        rep = V11 / "verify" / f"{cid}.json"
        res = json.loads(rep.read_text("utf-8"))["result"] if rep.is_file() else "NOT RUN"
        raw = json.loads((DS / "cases" / cid / "case.json").read_text("utf-8"))
        TfA4Case.model_validate(raw)
        (added if res == "PASS" else rejected).append((cid, res, raw))
    entries += [raw for _, _, raw in added]
    (V11 / "tag_corrections.json").write_text(json.dumps(log, indent=1), "utf-8")
    blob = json.dumps(entries, indent=2, sort_keys=True).encode("utf-8")
    cls = collections.Counter(e["cause_class"] for e in entries)
    acc = collections.Counter(e.get("evidence_access", "full") for e in entries)
    tagc = collections.Counter(t for e in entries for t in e["challenge_tags"])
    print("v1.1 cases", len(entries), dict(cls), dict(acc))
    print("tag changes", len(log), "rejected additions", [(c, r) for c, r, _ in rejected])
    print("tags", dict(sorted(tagc.items())))
    if freeze:
        (DS / "manifests" / "tf-a4-v1.1.json").write_bytes(blob)
        sha = hashlib.sha256(blob).hexdigest()
        (DS / "manifests" / "tf-a4-v1.1.sha256").write_text(f"{sha}  tf-a4-v1.1.json\n", "utf-8")
        (DS / "manifests" / "tf-a4-v1.1.freeze.json").write_text(json.dumps({
            "frozen_at": dt.datetime.now(dt.UTC).isoformat(timespec="seconds"),
            "manifest": "tf-a4-v1.1.json", "manifest_sha256": sha, "cases": len(entries),
            "by_class": dict(cls), "by_evidence_access": dict(acc),
            "derived_from": "tf-a4-v1.json (frozen, unchanged)",
            "changes": "datasets/tf-a4/v1.1/README.md",
            "freeze_approval": "owner instruction 4 Dec 2026: 'create and validate a new version, then re-freeze it properly'",
            "rejected_additions": [{"case_id": c, "result": r} for c, r, _ in rejected],
        }, indent=2) + "\n", "utf-8")
        print("frozen", sha)


main("--freeze" in sys.argv)
