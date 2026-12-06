# ruff: noqa: E501
"""Reinvestigation executions: disposable copy, path safety, dataset protection, no model call."""

import hashlib
import os
import uuid
from pathlib import Path

import pytest

from traceforge import executions as ex
from traceforge.investigation import get_factory, get_session_factory

REPO = Path(__file__).resolve().parents[3]


def tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(root.rglob("*")):
        if p.is_file() and ".git" not in p.parts and "__pycache__" not in p.parts:
            h.update(p.relative_to(root).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


@pytest.fixture
def scratch(tmp_path, monkeypatch):
    root = tmp_path / "repos"
    root.mkdir()
    monkeypatch.setattr(ex, "exec_root", lambda: root)
    return root


def _mk_execution(client, session_factory, scratch):
    """A reinvestigation incident (created the way POST /reinvestigate does) with a workspace."""
    from traceforge.incidents.models import AuditEvent

    inc = client.post("/incidents", json={"case_id": "tfa4-001", "service": "shop_api"}).json()
    iid = uuid.UUID(inc["id"])
    with session_factory() as db:
        db.add(
            AuditEvent(
                incident_id=iid,
                actor="system",
                event_type=ex.ORIGIN_EVENT,
                from_state=None,
                to_state=None,
                payload={"origin_incident_id": str(uuid.uuid4())},
                payload_sha256="0" * 64,
            )
        )
        db.commit()
    ws = scratch / f"inv-{iid}"
    (ws / "lab/app").mkdir(parents=True)
    (ws / "lab/app/a.py").write_text("x = 1\n")
    (ws / ".git").mkdir()
    (ws / ".git/config").write_text("secret-ish")
    return iid, ws


@pytest.mark.parametrize(
    "bad", ["../x", "a/../../x", "/etc/passwd", "C:/Windows", "a\x00b", "\\\\host\\s"]
)
def test_safe_join_rejects_escapes(tmp_path, bad):
    with pytest.raises(ValueError):
        ex.safe_join(tmp_path, bad)


def test_safe_join_rejects_symlinks(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "s.txt").write_text("secret")
    ws = tmp_path / "ws"
    ws.mkdir()
    try:
        os.symlink(outside, ws / "link", target_is_directory=True)
    except OSError:
        pytest.skip("symlinks not permitted on this machine")
    with pytest.raises(ValueError):
        ex.safe_join(ws, "link/s.txt")
    assert ex.safe_join(ws, "") == ws


def test_files_api_lists_reads_and_hides_git(client, session_factory, scratch):
    iid, _ = _mk_execution(client, session_factory, scratch)
    top = client.get(f"/incidents/{iid}/execution/files").json()
    assert [i["name"] for i in top["items"]] == ["lab"]  # .git is never shown
    f = client.get(f"/incidents/{iid}/execution/files", params={"path": "lab/app/a.py"}).json()
    assert f["content"] == "x = 1\n"
    assert (
        client.get(f"/incidents/{iid}/execution/files", params={"path": "../../etc"}).status_code
        == 400
    )
    assert (
        client.get(f"/incidents/{iid}/execution/files", params={"path": "nope"}).status_code == 404
    )


def test_delete_removes_only_this_workspace_and_keeps_the_record(client, session_factory, scratch):
    iid, ws = _mk_execution(client, session_factory, scratch)
    other = scratch / "inv-other"
    other.mkdir()
    (other / "keep.txt").write_text("k")
    client.app.dependency_overrides[get_session_factory] = lambda: session_factory
    info = client.get(f"/incidents/{iid}/execution").json()
    assert (
        info["kind"] == "reinvestigation"
        and info["workspace"]["exists"]
        and info["workspace"]["files"] == 1
    )
    assert client.delete(f"/incidents/{iid}/execution").json()["removed"] is True
    assert not ws.exists() and (other / "keep.txt").exists()
    assert client.get(f"/incidents/{iid}").status_code == 200  # the incident record stays
    events = [e["event_type"] for e in client.get(f"/incidents/{iid}/events").json()]
    assert ex.CLEANED_EVENT in events
    assert client.get(f"/incidents/{iid}/execution").json()["workspace"]["cleaned"] is True
    client.app.dependency_overrides.pop(get_session_factory, None)


def test_delete_and_files_refused_for_a_plain_investigation(client):
    inc = client.post("/incidents", json={"case_id": "tfa4-001", "service": "shop_api"}).json()
    assert client.delete(f"/incidents/{inc['id']}/execution").status_code == 409
    assert client.get(f"/incidents/{inc['id']}/execution/files").status_code == 404
    assert client.get(f"/incidents/{inc['id']}/execution").json()["kind"] == "investigation"


def test_reinvestigate_checks_before_creating_anything(client, session_factory):
    from traceforge.incidents import repository

    class NoProvider:
        def check(self, settings, incident):
            from fastapi import HTTPException

            raise HTTPException(503, "no LLM provider is configured")

    client.app.dependency_overrides[get_factory] = lambda: NoProvider()
    try:
        inc = client.post("/incidents", json={"case_id": "tfa4-001", "service": "shop_api"}).json()
        r = client.post(f"/incidents/{inc['id']}/reinvestigate")
        assert r.status_code == 503
        with session_factory() as db:
            assert repository.list_incidents(db, None, 50, 0)[1] == 1  # no second incident
        manual = client.post(
            "/incidents", json={"symptom": "slow checkout", "service": "shop_api"}
        ).json()
        assert client.post(f"/incidents/{manual['id']}/reinvestigate").status_code == 422
    finally:
        client.app.dependency_overrides.pop(get_factory, None)


def test_reinvestigate_creates_a_new_incident_and_never_touches_the_origin(
    client, session_factory, monkeypatch
):
    started = []
    monkeypatch.setattr(ex, "investigate", lambda sf, factory, settings, iid: started.append(iid))

    class Ready:
        def check(self, settings, incident):
            return None

    client.app.dependency_overrides[get_factory] = lambda: Ready()
    try:
        origin = client.post(
            "/incidents", json={"case_id": "tfa4-001", "service": "shop_api"}
        ).json()
        before = client.get(f"/incidents/{origin['id']}/events").json()
        r = client.post(f"/incidents/{origin['id']}/reinvestigate")
        assert r.status_code == 202
        new_id = r.json()["incident_id"]
        assert new_id != origin["id"] and [str(s) for s in started] == [new_id]
        assert client.get(f"/incidents/{origin['id']}/events").json() == before  # history untouched
        assert (
            client.get(f"/incidents/{new_id}/execution").json()["origin_incident_id"]
            == origin["id"]
        )
        kids = client.get(f"/incidents/{origin['id']}/execution").json()["reinvestigations"]
        assert [k["incident_id"] for k in kids] == [new_id]
    finally:
        client.app.dependency_overrides.pop(get_factory, None)


def test_browsing_never_calls_the_model(client, session_factory, scratch, monkeypatch):
    from traceforge.agent import gateway

    def boom(*a, **k):
        raise AssertionError("browsing must not call the model")

    monkeypatch.setattr(gateway, "chat", boom)
    iid, _ = _mk_execution(client, session_factory, scratch)
    for url in (
        f"/incidents/{iid}/execution",
        f"/incidents/{iid}/execution/files",
        f"/incidents/{iid}/events",
        f"/incidents/{iid}",
    ):
        assert client.get(url).status_code == 200


@pytest.mark.skipif(
    not (REPO / "datasets/cases/tfa4-001/mutation.patch").exists(), reason="dataset not present"
)
def test_building_and_deleting_a_copy_leaves_the_dataset_unchanged(tmp_path):
    from traceforge.agent.e2e import build_repo, rm_tree
    from traceforge.agent.real_sources import ManifestCaseSource

    datasets = REPO / "datasets"
    case = ManifestCaseSource(datasets / "manifests/tf-a4-v1.1.json").get("tfa4-001")
    watched = [datasets / "cases/tfa4-001", datasets / "hidden_tests", REPO / "lab"]
    before = {str(p): tree_hash(p) for p in watched if p.exists()}
    dest = tmp_path / "inv-x"
    repo, _ = build_repo(case, datasets, dest)
    (repo / "lab").rglob("*.py").__next__().write_text(
        "# scribbled by the execution\n"
    )  # edit the COPY
    rm_tree(dest)
    assert before == {str(p): tree_hash(p) for p in watched if p.exists()}
