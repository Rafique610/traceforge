"""Read-only insight endpoints: snapshots are served as committed; system facts are real."""


def test_system_reports_mode_and_counts(client):
    r = client.get("/insights/system")
    assert r.status_code == 200
    body = r.json()
    assert body["db"] == "up" and body["incidents_total"] == 0
    assert body["showcase"] is False and isinstance(body["model_calls_enabled"], bool)


def test_snapshots_hold_the_committed_results(client):
    exp = client.get("/insights/experiments").json()
    g1 = next(c for c in exp["conditions"] if c["id"] == "G1")
    assert (g1["verified"]["n"], g1["verified"]["of"]) == (51, 106)
    repo = client.get("/insights/repository").json()
    assert repo["files"] and repo["graph_stats"]["nodes"] > 0
    demo = client.get("/insights/demo-cases").json()
    assert {d["case_id"] for d in demo} >= {"tfa4-086", "tfa4-160"}


def test_unknown_snapshot_is_404(client):
    assert client.get("/insights/nope").status_code == 404


def test_saved_runs_snapshot_matches_the_ledger_counts(client):
    """Saved runs tab shows ledger rows unchanged: G1 test split = 51 of 106 ordinary verified."""
    d = client.get("/insights/results").json()
    cols = d["columns"]
    assert all(len(r) == len(cols) for r in d["rows"])
    g1 = d["conditions"].index("G1/hybrid/v5/incident_only/baseten:zai-org/GLM-5.3-Flash")
    rows = [dict(zip(cols, r, strict=True)) for r in d["rows"] if r[1] == g1 and r[2] == "test"]
    ordinary = [r for r in rows if r["category"] == "ordinary"]
    assert len(ordinary) == 106
    assert sum(r["status"] == "VERIFIED" for r in ordinary) == 51
