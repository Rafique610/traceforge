import json, re
from pathlib import Path
R = Path(r"D:/TraceForge/repo/datasets"); S = json.load(open(r"D:/TraceForge/audit-2026-12-04/static.json"))
recs = S["recs"]; pairs = S["cross"]["dev_gold_symbol_reused_in_test"]
def tok(s): return set(re.findall(r"[a-z0-9]+", s.lower()))
def hunks(cid):
    p = R/"cases"/cid/"mutation.patch"
    return {l for l in p.read_text("utf-8").splitlines() if l[:1] in "+-" and not l.startswith(("+++","---"))} if p.is_file() else set()
dev = [i for i in recs if recs[i]["split"] == "dev"]
out = []
for t, g in pairs:
    for d in dev:
        if g not in recs[d]["gold"]: continue
        a, b = tok(recs[t]["incident"]), tok(recs[d]["incident"])
        ht, hd = hunks(t), hunks(d)
        out.append({"final": t, "dev": d, "symbol": g, "incident_jaccard": round(len(a&b)/len(a|b), 2),
                    "same_family": recs[t]["family"] == recs[d]["family"],
                    "same_mechanism": bool({m.lower() for m in recs[t]["mechanisms"]} & {m.lower() for m in recs[d]["mechanisms"]}),
                    "identical_patch_lines": len(ht & hd), "same_removed_line": bool({l for l in ht if l[0]=='-'} & {l for l in hd if l[0]=='-'})})
json.dump(out, open("overlap.json","w"), indent=1)
for o in out: print(o)
print("final cases", len({o['final'] for o in out}))
