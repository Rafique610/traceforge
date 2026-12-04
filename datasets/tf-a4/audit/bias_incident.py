"""Incident-only retrieval-bias labels + dev/final overlap audit (TF-A4 audit, 5 Dec 2026).
Query = incident_text ONLY (team decision). Gold = retrieval_bench.a4_gold.resolve_gold.
Run from repo/backend: .venv/Scripts/python.exe ../../audit-2026-12-05/bias_incident.py"""
import collections, json, re, tempfile
from pathlib import Path
import numpy as np
from traceforge.codeintel import build_graph
from traceforge.contracts.tfa4_case import TfA4Case
from traceforge.faultgen import lab_tree
from traceforge.faultgen.generate import materialize
from traceforge.index.embedder import OllamaEmbedder
from traceforge.retrieval.corpus import build_corpus
from traceforge.retrieval_bench.a4_gold import incident_query, resolve_gold
ROOT = lab_tree.repo_root(); DS = ROOT / "datasets"; OUT = Path(__file__).parent
STOP = set("a an the of to in on for and or is are was be by at it as with from this that not no get set def self return none true false test s".split())
SEM_HIGH = 0.40
def toks(s):
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", s)
    return [t for t in re.split(r"[^a-z0-9]+", s.lower()) if t and t not in STOP]
t = materialize("", Path(tempfile.mkdtemp()) / "t", ROOT / "lab", "billing")
corpus = build_corpus(build_graph(t, base_sha="audit5", cache_dir=None))
df = {}
for c in corpus.chunks:
    if c.kind == "test": continue
    svc = c.path.split("/")[1]
    df.setdefault(svc, collections.Counter()).update(set(toks(c.name)))
frozen = {x["case_id"] for x in json.loads((DS / "manifests" / "tf-a4-v1.json").read_text("utf-8"))}
cases = {d.name: TfA4Case.model_validate_json((d / "case.json").read_bytes()) for d in sorted((DS / "cases").glob("tfa4-*"))}
emb = OllamaEmbedder()
out = {}
for cid, k in cases.items():
    if cid not in frozen or k.cause_class not in ("configuration", "application_code"): continue
    q = incident_query(k); qt = set(toks(q))
    gold, _ = resolve_gold(k, corpus)
    gtok = set()
    for g in gold: gtok |= set(toks(corpus.by_hit[g].name))
    for s in k.gold_symbols: gtok |= set(toks(s.qualname))
    for key in k.gold_config_keys: gtok |= set(toks(key.split(".", 1)[-1]))
    shared = sorted(gtok & qt); dfs = df.get(k.service, collections.Counter())
    rare = [x for x in shared if dfs[x] <= 3]
    v = emb.embed([q, *[corpus.by_hit[g].text[:2000] for g in sorted(gold)]])
    sem = round(float(np.max(v[1:] @ v[0])), 3)
    mods = re.findall(r"\b((?:app|worker|billing)(?:\.[a-z_]+)+)\b", q)
    paths = re.findall(r"[\w/]+\.(?:py|toml|yaml|yml)\b", q)
    lex, se, st = bool(rare), sem >= SEM_HIGH, bool(mods or paths)
    n = lex + se + st
    label = "combination" if n >= 2 else "lexical" if lex else "semantic" if se else "structural" if st else "none"
    out[cid] = {"label": label, "shared_gold_tokens": shared, "rare_shared": rare, "cosine": sem,
                "module_or_path_mentions": mods + paths, "gold": sorted(gold), "incident_words": len(q.split())}
json.dump(out, open(OUT / "bias_incident.json", "w"), indent=1)
print("labels", collections.Counter(x["label"] for x in out.values()))
print("no shared gold token", sum(not x["shared_gold_tokens"] for x in out.values()), "rare token", sum(bool(x["rare_shared"]) for x in out.values()))
print("cosine median", np.median([x["cosine"] for x in out.values()]), "path/module mention", [c for c, x in out.items() if x["module_or_path_mentions"]])
