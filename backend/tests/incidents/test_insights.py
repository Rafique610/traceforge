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
