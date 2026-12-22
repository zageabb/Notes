"""Private workspace bootstrap on synthetic UDA fixtures only."""
from io import BytesIO
import json
import zipfile

import pytest

from notes_app import create_app
from notes_app.models import Account, Note, Notebook, Workspace, WorkspaceMembership, db
from notes_app.workspaces import WorkspaceError

OWNER = "workspace-owner@example.invalid"
TOKEN = "synthetic_workspace_assertion_" + "x" * 32
ORIGIN = "https://notes.example.invalid"
HEADERS = {"X-UDA-User": OWNER, "X-Notes-Proxy-Assertion": TOKEN, "X-Notes-Request": "1", "Origin": ORIGIN}
URL = "/api/v3/workspace/bootstrap"


def config(tmp_path, mode="uda-owner", owner=OWNER):
    return {"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'notes.db'}",
            "UPLOAD_FOLDER": str(tmp_path / "uploads"), "NOTES_AUTH_MODE": mode,
            "NOTES_UDA_OWNER": owner, "NOTES_UDA_ASSERTION": TOKEN, "NOTES_PUBLIC_ORIGIN": ORIGIN}


def test_owner_provisions_existing_library_and_new_notebooks(tmp_path):
    # Simulate the actual transition from a legacy database.
    old = create_app(config(tmp_path, "legacy"))
    c = old.test_client()
    notebook_id = c.post("/api/notebooks", json={"name": "Fixture notebook"}).json["id"]
    section_id = c.post("/api/v3/sections", json={"notebook_id": notebook_id, "name": "Fixture section"}).json["id"]
    note = c.post("/api/notes", json={"title": "Fixture", "content": "before", "notebook_id": notebook_id, "section_id": section_id}).json
    nid = note["id"]
    aid = c.post(f"/api/notes/{nid}/attachments", data={"file": (BytesIO(b"synthetic attachment"), "test.txt")}).json["id"]
    c.patch(f"/api/notes/{nid}", json={"content": "after"})
    before = c.get(f"/api/notes/{nid}/versions").json
    assert c.get("/api/v3/workspace").json["available"] is False
    assert c.post(URL, json={"confirm": True}).status_code == 403
    app = create_app(config(tmp_path))
    c = app.test_client()
    assert c.get("/api/v3/workspace", headers=HEADERS).json == {"available": True, "provisioned": False, "multiuser": False}
    assert c.post(URL, json={"confirm": True}).status_code == 401
    assert c.post(URL, json={"confirm": True}, headers={**HEADERS, "X-UDA-User": "other@example.invalid"}).status_code == 403
    assert c.post(URL, json={"confirm": True}, headers={**HEADERS, "Origin": "https://other.example.invalid"}).status_code == 403
    assert c.post(URL, json={"confirm": False}, headers=HEADERS).status_code == 400
    result = c.post(URL, json={"confirm": True}, headers=HEADERS)
    assert result.status_code == 201 and result.json["provisioned"] and not result.json["multiuser"]
    assert old.test_client().get(f"/api/notes/{nid}").status_code == 403
    wid = result.json["workspace"]["id"]
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 200
    assert c.get(f"/api/notes/{nid}", headers=HEADERS).json["section_id"] == section_id
    assert c.get(f"/api/notes/{nid}/versions", headers=HEADERS).json == before
    assert c.get(f"/attachments/{aid}", headers=HEADERS).data == b"synthetic attachment"
    new_nb = c.post("/api/notebooks", json={"name": "New private notebook"}, headers=HEADERS).json["id"]
    new_note = c.post("/api/notes", json={"notebook_id": new_nb, "title": "New private note"}, headers=HEADERS)
    assert new_note.status_code == 201
    assert c.get("/", headers=HEADERS).status_code == 200
    with app.app_context():
        assert Account.query.count() == Workspace.query.count() == WorkspaceMembership.query.count() == 1
        assert all(n.workspace_id == wid for n in Notebook.query.all())
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip", headers=HEADERS).data)) as archive:
        backup = json.loads(archive.read("notes.json"))
        assert backup["workspaces"][0]["id"] == wid
        assert backup["memberships"][0]["role"] == "owner"
        assert all(n["workspace_id"] == wid for n in backup["notebooks"])
        assert backup["accounts"][0]["principal"] == OWNER
    restarted = create_app(config(tmp_path)).test_client()
    assert restarted.get("/api/v3/workspace", headers=HEADERS).json == result.json
    with pytest.raises(WorkspaceError, match="legacy access is disabled"):
        create_app(config(tmp_path, "legacy"))
    with pytest.raises(WorkspaceError, match="does not match"):
        create_app(config(tmp_path, owner="new-owner@example.invalid"))


def test_corrupt_location_blocks_bootstrap_without_partial_ownership(tmp_path):
    app = create_app(config(tmp_path))
    with app.app_context():
        db.session.add(Note(title="Orphan", notebook_id=999999))
        db.session.commit()
    c = app.test_client()
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 409
    with app.app_context():
        assert Account.query.count() == Workspace.query.count() == WorkspaceMembership.query.count() == 0
        assert all(n.workspace_id is None for n in Notebook.query.all())


def test_provisioned_restart_rejects_unassigned_notebooks_and_unexpected_members(tmp_path):
    app = create_app(config(tmp_path))
    c = app.test_client()
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    with app.app_context():
        bad = Notebook(name="Unassigned")
        db.session.add(bad)
        db.session.commit()
        badid = bad.id
    with pytest.raises(WorkspaceError, match="ownership is inconsistent"):
        create_app(config(tmp_path))
    with app.app_context():
        db.session.delete(db.session.get(Notebook, badid))
        extra = Account(principal="extra@example.invalid")
        db.session.add(extra)
        db.session.commit()
    with pytest.raises(WorkspaceError, match="Multiple or incomplete"):
        create_app(config(tmp_path))


def test_failed_provisioning_rolls_back(tmp_path, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    app = create_app(config(tmp_path))
    original = db.session.commit
    def fail():
        raise SQLAlchemyError("synthetic failure")
    monkeypatch.setattr(db.session, "commit", fail)
    c = app.test_client()
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 500
    monkeypatch.setattr(db.session, "commit", original)
    with app.app_context():
        assert not Workspace.query.count() and not Account.query.count() and not WorkspaceMembership.query.count()
        assert all(n.workspace_id is None for n in Notebook.query.all())
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
