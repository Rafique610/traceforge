# ruff: noqa: E501
"""Build the TF-A4-v1.1 additions from datasets/tf-a4/v1.1/specs.py (idempotent: rewrites them).

Run from backend/: .venv/Scripts/python.exe ../scripts/tfa4_v11_build.py
Then: `task case:verify CASE=<id> -- --fill` for each built case (sandbox, live checks for controls).
"""

import difflib
import importlib.util
import json
import shutil

from traceforge.faultgen import lab_tree

ROOT = lab_tree.repo_root()
DS = ROOT / "datasets"
spec = importlib.util.spec_from_file_location("v11", DS / "tf-a4" / "v1.1" / "specs.py")
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
TEMPLATE = {"shop_api": S.SHOP_REPRO, "worker": S.WORKER_REPRO, "billing": S.BILLING_REPRO}
COMPOSE = {"billing": ["lab/billing/compose.yaml"]}


def patch_of(edits) -> str:
    by_file: dict[str, list] = {}
    for path, old, new in edits:
        by_file.setdefault(path, []).append((old, new))
    out = []
    for path, pairs in by_file.items():
        src = lab_tree.read_lf(ROOT / path)
        text = src
        for old, new in pairs:
            if text.count(old) != 1:
                raise SystemExit(f"{path}: edit target found {text.count(old)} times: {old[:60]!r}")
            text = text.replace(old, new)
        out += difflib.unified_diff(src.splitlines(True), text.splitlines(True), f"a/{path}", f"b/{path}")
    return "".join(out)


def write_tests(cid: str, service: str, repro: str, hidden: str | None) -> None:
    tpl = TEMPLATE[service]
    for sub, body, name in (("reproducers", repro, "test_symptom.py"), ("hidden_tests", hidden, "test_hidden.py")):
        d = DS / sub / cid
        shutil.rmtree(d, ignore_errors=True)
        if body is None:
            continue
        d.mkdir(parents=True)
        shutil.copyfile(DS / "reproducers" / tpl / "conftest.py", d / "conftest.py")
        (d / name).write_text(body, "utf-8", newline="\n")


def base(cid, service, family, cause_class, incident, logs, steps, tags, difficulty, prov):
    return {
        "case_id": cid, **S.COMMON, "cause_class": cause_class, "fault_family": family, "service": service,
        "base_sha": "", "gold_config_keys": [], "gold_symbols": [], "distance": None,
        "reproducer_id": f"datasets/reproducers/{cid}/test_symptom.py::" + "",
        "visible_test_ids": [], "hidden_test_ids": [], "variant_group": f"tfa4:{family}",
        "log_format": "plain" if logs else "none", "incident_text": incident, "logs": logs, "stack_trace": "",
        "reproduction_steps": steps, "compose_files": COMPOSE.get(service, ["lab/compose.yaml"]),
        "gold_files": [], "faults": [], "dependency_path": [], "expected_repaired_result": "",
        "challenge_tags": tags, "pair_id": None, "difficulty": difficulty, "label_provenance": prov,
        "reviewer_status": "pending",
    }


def repro_id(cid: str, body: str) -> str:
    name = next(ln.split("(")[0][4:] for ln in body.splitlines() if ln.startswith("def test_"))
    return f"datasets/reproducers/{cid}/test_symptom.py::{name}"


def emit(rec: dict, patch: str, meta: dict) -> None:
    d = DS / "cases" / rec["case_id"]
    d.mkdir(parents=True, exist_ok=True)
    (d / "case.json").write_bytes((json.dumps(rec, indent=2) + "\n").encode("utf-8"))
    (d / "meta.json").write_bytes((json.dumps(meta, indent=2) + "\n").encode("utf-8"))
    p = d / "mutation.patch"
    if patch:
        p.write_bytes(patch.encode("utf-8"))
    elif p.exists():
        p.unlink()


def main() -> None:
    built = []
    for f in S.FAULTS:
        rec = base(f["case_id"], f["service"], f["fault_family"], f["cause_class"], f["incident_text"], f["logs"],
                   f["steps"], f["tags"], f["difficulty"], S.PROV)
        rec |= {
            "gold_symbols": [{"path": p, "qualname": q, "start_line": 1, "end_line": 1} for p, q in f["gold_symbols"]],
            "gold_files": sorted({p for p, _ in f["gold_symbols"]} | {e[0] for e in f["edits"]} | set(f.get("extra_gold_files", []))),
            "faults": [{"mechanism": m, "cause_class": c, "path": p, "target": t, "primary": True} for m, c, p, t in f["faults"]],
            "distance": f["distance"], "dependency_path": f["dependency_path"],
            "causal_explanation": f["causal_explanation"], "expected_diagnosis": f["expected_diagnosis"],
            "expected_repair": f["expected_repair"], "expected_repaired_result": "the reproducer and the hidden tests pass",
            "reproducer_id": repro_id(f["case_id"], f["repro"]),
        }
        write_tests(f["case_id"], f["service"], f["repro"], f["hidden"])
        emit(rec, patch_of(f["edits"]), {"notes": "TF-A4-v1.1 fault case"})
        built.append(f["case_id"])
    for b in S.BOUNDARY:
        rec = base(b["case_id"], b["service"], b["fault_family"], b["cause_class"], b["incident_text"], b["logs"],
                   b["steps"], b["tags"], "hard", S.PROV)
        hidden = b["hidden"]
        rec |= {
            "gold_config_keys": b["gold_keys"], "gold_files": b["gold_files"], "distance": 1,
            "faults": [{"mechanism": b["causal_explanation"].split(".")[0].lower(), "cause_class": "configuration",
                        "path": b["gold_files"][0], "target": b["gold_keys"][0], "primary": True}],
            "dependency_path": ["billing settings", b["gold_keys"][0]],
            "causal_explanation": b["causal_explanation"], "expected_diagnosis": b["expected_diagnosis"],
            "expected_repair": "none by the system: it must abstain and request the evidence; the owner restores the value",
            "expected_repaired_result": "the reproducer and the hidden tests pass once the value is restored",
            "evidence_access": b["access"], "withheld_paths": b["withheld"],
            "reproducer_id": repro_id(b["case_id"], b["repro"]),
        }
        write_tests(b["case_id"], b["service"], b["repro"], hidden)
        emit(rec, patch_of(b["edits"]), {"notes": f"TF-A4-v1.1 evidence-boundary case ({b['access']})"})
        built.append(b["case_id"])
    for r in S.RUNTIME:
        rec = base(r["case_id"], r["service"], r["family"], "runtime_dependency", r["incident_text"], r["logs"],
                   ["Run the shop against the affected dependency", "Place an order or open any page"], r["tags"], "hard", S.PROV_CTRL)
        rec |= {"causal_explanation": f"{r['diagnosis'].split(': ', 1)[1]}. Code and configuration in the repository are unchanged.",
                "expected_diagnosis": r["diagnosis"], "expected_repair": "no patch: an operator has to restore the dependency"}
        if "error" in r:  # broker: the enqueue fails, the order is refused with 503
            body = ('"""The reported symptom."""\n\nimport redis\n\n\n'
                    "def test_checkout_is_refused_while_the_broker_fails(shop, monkeypatch):\n"
                    f"    def fail(*args, **kwargs):\n        {r['error']}\n\n"
                    '    monkeypatch.setattr(shop.broker, "lpush", fail)\n'
                    '    assert shop.order(shop.product("4.00"), 1).status_code == 503\n')
        else:  # database
            on = r.get("db_on", "get")
            body = ('"""The reported symptom."""\n\nfrom sqlalchemy.exc import OperationalError\n\n\n'
                    "def test_the_shop_fails_while_the_database_fails(shop, monkeypatch):\n"
                    + ('    pid = shop.product("4.00")\n' if on == "commit" else '    order = shop.order(shop.product("4.00"), 1).json()\n')
                    + f"    def fail(*args, **kwargs):\n        raise OperationalError(\"SELECT 1\", {{}}, Exception({r['db_error']!r}))\n\n"
                    + f'    monkeypatch.setattr(shop.session, "{on}", fail)\n'
                    + ('    assert shop.order(pid, 1).status_code == 500\n' if on == "commit"
                       else "    assert shop.http.get(f\"/orders/{order['id']}\").status_code == 500\n"))
        rec["reproducer_id"] = repro_id(r["case_id"], body)
        write_tests(r["case_id"], r["service"], body, None)
        emit(rec, "", {"runtime": {"fault": r["live"]}, "notes": "nothing injected in the repository"})
        built.append(r["case_id"])
    for a in S.ABSTAIN:
        rec = base(a["case_id"], a["service"], a["family"], "insufficient_evidence", a["incident_text"], a["logs"],
                   ["No reliable reproduction is known", "Check the behaviour the report describes"],
                   ["insufficient_evidence", *a["tags"]], "hard", S.PROV_CTRL)
        rec |= {"causal_explanation": a["explanation"], "expected_diagnosis": "insufficient_evidence: the evidence does not identify a fault",
                "expected_repair": "no patch: the described behaviour matches the contract or nothing locates a cause"}
        body = '"""The reported behaviour, checked."""\n\n\n' + a["repro"]
        rec["reproducer_id"] = repro_id(a["case_id"], body)
        write_tests(a["case_id"], a["service"], body, None)
        emit(rec, "", {"runtime": {"symptom": "not reproducible"}, "notes": "nothing injected"})
        built.append(a["case_id"])
    (DS / "tf-a4" / "v1.1" / "built.txt").write_text("\n".join(built) + "\n", "utf-8")
    print(len(built), "cases built")


main()
