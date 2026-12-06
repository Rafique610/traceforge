"""Re-index trigger: `python -m traceforge.index watch` (polling fingerprint + incremental sync)."""

import json

from traceforge.index.__main__ import fingerprint, main


def _repo(tmp_path):
    r = tmp_path / "r"
    r.mkdir()
    (r / "a.py").write_text("def alpha(x):\n    return x + 1\n")
    (r / "b.py").write_text("from a import alpha\n\n\ndef beta(x):\n    return alpha(x)\n")
    return r


def test_fingerprint_changes_on_edit_add_and_delete(tmp_path):
    r = _repo(tmp_path)
    f0 = fingerprint(r)
    assert fingerprint(r) == f0  # stable when nothing changed
    (r / "a.py").write_text("def alpha(x):\n    return x + 2\n")
    f1 = fingerprint(r)
    (r / "c.py").write_text("X = 1\n")
    f2 = fingerprint(r)
    (r / "c.py").unlink()
    (r / "b.py").rename(r / "bb.py")
    f3 = fingerprint(r)
    assert len({f0, f1, f2, f3}) == 4
    (r / "__pycache__").mkdir()
    (r / "__pycache__" / "x.pyc").write_bytes(b"0")
    assert fingerprint(r) == f3  # caches are ignored


def test_watch_syncs_once_then_only_on_change(tmp_path, capsys):
    r, ns = _repo(tmp_path), tmp_path / "ns"
    args = ["watch", "--repo", str(r), "--namespace-root", str(ns), "--fake", "--interval", "0"]
    assert main([*args, "--max-cycles", "3"]) == 0
    runs = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert len(runs) == 1 and runs[0]["reparsed"] == 2  # three polls, one sync
    (r / "a.py").write_text("def alpha(x):\n    return x + 2\n")
    assert main([*args, "--max-cycles", "1"]) == 0
    [run] = [json.loads(x) for x in capsys.readouterr().out.splitlines()]
    assert run["reparsed"] == 1  # facts cache: only the edited file is parsed again
    assert run["modified"] >= 1 and run["texts_embedded"] >= 1 and run["reused"] >= 1
