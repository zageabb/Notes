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


def test_endpoint_policy_default_deny(tmp_path):
    from notes_app.acl import permits, ENDPOINT_CAPABILITY
    app = create_app(config(tmp_path))
    endpoints = {r.endpoint for r in app.url_map.iter_rules()} - {"notes.health"}
    assert set(ENDPOINT_CAPABILITY) == endpoints
    assert all(permits("owner", endpoint) for endpoint in endpoints)
    assert not permits("owner", "notes.future_unreviewed_route")
    assert not permits("unknown", "notes.get_note")
    for role in ("reviewer", "viewer"):
        assert permits(role, "notes.get_note")
        assert not permits(role, "notes.update_note")
        assert not permits(role, "notes.ai_chat")
    assert permits("editor", "notes.update_note")
    assert not permits("editor", "notes.delete_notebook")
    assert permits("admin", "notes.delete_notebook")
    for role in ("admin", "editor", "reviewer", "viewer"):
        for endpoint in ("static", "notes.index", "notes.export_backup", "notes.ai_settings_save", "notes.purge_note"):
            assert not permits(role, endpoint)
    app.add_url_rule("/unreviewed", "notes.future_unreviewed_route", lambda: "private")
    assert app.test_client().get("/unreviewed", headers=HEADERS).status_code == 403


def test_scoped_owner_api_excludes_unassigned_data(tmp_path, monkeypatch):
    from notes_app.models import Attachment, NoteRevision, Section, Tag
    from pathlib import Path
    app = create_app(config(tmp_path))
    c = app.test_client()
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    nb = c.post("/api/notebooks", json={"name": "Visible"}, headers=HEADERS).json["id"]
    sec = c.post("/api/v3/sections", json={"name": "Visible section", "notebook_id": nb}, headers=HEADERS).json["id"]
    nid = c.post("/api/notes", json={"title": "common visible", "notebook_id": nb, "section_id": sec}, headers=HEADERS).json["id"]
    # Inject an unassigned subtree after startup. No other identities are admitted.
    with app.app_context():
        hidden = Notebook(name="unassigned secret notebook")
        db.session.add(hidden)
        db.session.flush()
        hs = Section(name="secret section", notebook_id=hidden.id)
        db.session.add(hs)
        db.session.flush()
        hn = Note(title="common secret", content="private canary", notebook_id=hidden.id, section_id=hs.id)
        hn.tags = [Tag(name="private canary tag")]
        db.session.add(hn)
        db.session.flush()
        ha = Attachment(note_id=hn.id, original_name="secret.txt", stored_name="secret-fixture.txt",
                        extracted_text="private canary attachment")
        hr = NoteRevision(note_id=hn.id, title="secret history", content="private canary", notebook_id=hidden.id)
        db.session.add_all([ha, hr])
        db.session.commit()
        hnb, hsid, hnote, hatt, hrev = hidden.id, hs.id, hn.id, ha.id, hr.id
        (Path(app.config["UPLOAD_FOLDER"]) / ha.stored_name).write_text("private canary file")
    def call(method, path, **kwargs):
        return c.open(path, method=method, headers=HEADERS, **kwargs)
    assert hnb not in [n["id"] for n in call("GET", "/api/notebooks").json]
    assert hsid not in [s["id"] for s in call("GET", "/api/v3/sections").json]
    assert [n["id"] for n in call("GET", "/api/v3/navigation").json["items"]] == [nid]
    assert "private canary" not in call("GET", "/").text
    assert [n["id"] for n in call("GET", "/api/search?q=common").json] == [nid]
    assert not call("GET", "/api/search?q=canary").json
    assert not call("GET", f"/api/search?notebook={hnb}").json
    assert call("GET", f"/api/search?section={hsid}").status_code == 400
    for method, path in [
        ("GET", f"/api/notes/{hnote}"), ("PATCH", f"/api/notes/{hnote}"),
        ("POST", f"/api/notes/{hnote}/trash"), ("POST", f"/api/notes/{hnote}/archive"),
        ("POST", f"/api/notes/{hnote}/restore"), ("DELETE", f"/api/notes/{hnote}"),
        ("GET", f"/api/notes/{hnote}/versions"), ("GET", f"/export/note/{hnote}.md"),
        ("GET", f"/api/v3/export/{hnote}/manifest"), ("POST", f"/api/v3/export/{hnote}/pdf"),
        *[("GET", f"/export/note/{hnote}.{fmt}") for fmt in ("html", "docx", "pdf")],
        ("POST", f"/api/notes/{hnote}/attachments"), ("GET", f"/attachments/{hatt}"),
        ("DELETE", f"/api/attachments/{hatt}"), ("PATCH", f"/api/v3/sections/{hsid}"),
        ("DELETE", f"/api/v3/sections/{hsid}"), ("PATCH", f"/api/notebooks/{hnb}"),
        ("DELETE", f"/api/notebooks/{hnb}"), ("POST", f"/api/notes/{nid}/versions/{hrev}/restore"),
    ]:
        assert call(method, path).status_code == 404, (method, path)
    assert call("PATCH", f"/api/notes/{nid}", json={"notebook_id": hnb}).status_code == 400
    assert call("PATCH", f"/api/v3/sections/{sec}", json={"notebook_id": hnb}).status_code == 400
    assert call("POST", "/api/notes", json={"notebook_id": hnb}).status_code == 400
    prompts = []
    monkeypatch.setattr("notes_app.routes.ollama_generate", lambda prompt, **kw: prompts.append(prompt) or "answer")
    assert call("POST", "/api/ai/chat", json={"message": "common", "note_id": hnote}).status_code == 404
    assert call("POST", "/api/ai/chat", json={"message": "common", "scope": "section", "section_id": hsid}).status_code == 400
    assert call("POST", "/api/ai/skill", json={"note_id": hnote, "skill": "summarise"}).status_code == 400
    assert call("POST", "/api/ai/chat", json={"message": "common", "scope": "all"}).status_code == 200
    assert len(prompts) == 1 and "private canary" not in prompts[0] and "common visible" in prompts[0]
    with zipfile.ZipFile(BytesIO(call("GET", "/export/backup.zip").data)) as archive:
        assert "private canary" not in archive.read("notes.json").decode()
        assert "attachments/secret-fixture.txt" not in archive.namelist()
    new = call("POST", "/api/notebooks", json={"name": "New location"}).json["id"]
    assert call("PATCH", f"/api/v3/sections/{sec}", json={"notebook_id": new, "parent_id": None}).status_code == 200
    assert call("GET", f"/api/notes/{nid}").json["notebook_id"] == new
    with app.app_context():
        assert db.session.get(Note, hnote).notebook_id == hnb
        assert db.session.get(Attachment, hatt) is not None


def test_staged_roster_is_audited_and_never_grants_access(tmp_path):
    from notes_app.models import WorkspaceAccessPlanEvent
    from notes_app.migrate_postgres import read_snapshot
    app = create_app(config(tmp_path))
    c = app.test_client()
    path = "/api/v3/workspace/access-plan"
    email = "Future.Editor@example.invalid"
    other = {**HEADERS, "X-UDA-User": email}
    assert c.get(path, headers=HEADERS).status_code == 403
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    assert c.get(path, headers=HEADERS).json == {"active_access": False, "entries": [], "recent_audit": []}
    payload = {"principal": email, "role": "editor", "expected_event_id": 0, "confirm": True}
    assert c.post(path, json=payload, headers=other).status_code == 403
    assert c.post(path, json=payload, headers={k:v for k,v in HEADERS.items() if k != "X-Notes-Request"}).status_code == 403
    for invalid in ({"confirm": False}, {"principal": OWNER}, {"principal": "not-an-email"},
                    {"role": "owner"}, {"role": []}, {"expected_event_id": True}):
        assert c.post(path, json={**payload, **invalid}, headers=HEADERS).status_code == 400
    first = c.post(path, json=payload, headers=HEADERS)
    assert first.status_code == 201
    entry = first.json["entries"][0]
    assert entry["principal"] == email.lower() and entry["role"] == "editor"
    assert c.get("/api/notebooks", headers=other).status_code == 403
    assert c.get(path, headers=other).status_code == 403
    assert c.post(path, json=payload, headers=HEADERS).status_code == 409
    assert c.post(path, json={**payload, "expected_event_id": entry["id"]}, headers=HEADERS).status_code == 200
    second = c.post(path, json={**payload, "expected_event_id": entry["id"], "role": "admin"}, headers=HEADERS)
    assert second.status_code == 201
    latest = second.json["entries"][0]
    assert latest["previous_role"] == "editor" and latest["role"] == "admin"
    withdrawn = c.post(path, json={**payload, "expected_event_id": latest["id"], "role": None}, headers=HEADERS)
    assert withdrawn.status_code == 201
    assert withdrawn.json["entries"][0]["role"] is None
    assert len(withdrawn.json["recent_audit"]) == 3
    assert c.get("/api/v3/identity", headers=HEADERS).json["multiuser"] is False
    with app.app_context():
        assert Account.query.count() == WorkspaceMembership.query.count() == 1
        assert WorkspaceAccessPlanEvent.query.count() == 3
    restarted = create_app(config(tmp_path)).test_client()
    assert restarted.get(path, headers=HEADERS).json == withdrawn.json
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip", headers=HEADERS).data)) as archive:
        assert len(json.loads(archive.read("notes.json"))["access_plan_audit"]) == 3
    rows, _ = read_snapshot(tmp_path / "notes.db", tmp_path / "uploads")
    assert len(rows["notes_workspace_access_plan_event"]) == 3


def test_access_plan_additive_sqlite_upgrade(tmp_path):
    from sqlalchemy import text
    app = create_app(config(tmp_path))
    c = app.test_client()
    note = c.post("/api/notes", json={"title": "preserve me"}, headers=HEADERS).json
    with app.app_context():
        db.session.execute(text("DROP TABLE notes_workspace_access_plan_event"))
        db.session.commit()
    restarted = create_app(config(tmp_path)).test_client()
    assert restarted.get(f"/api/notes/{note['id']}", headers=HEADERS).json["title"] == "preserve me"
    assert restarted.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    assert restarted.get("/api/v3/workspace/access-plan", headers=HEADERS).json["entries"] == []


def test_access_plan_failed_commit_leaves_no_event(tmp_path, monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    from notes_app.models import WorkspaceAccessPlanEvent
    app = create_app(config(tmp_path))
    c = app.test_client()
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    payload = {"principal": "future@example.invalid", "role": "viewer", "expected_event_id": 0, "confirm": True}
    def fail():
        raise SQLAlchemyError("synthetic failure")
    with monkeypatch.context() as patch:
        patch.setattr(db.session, "commit", fail)
        assert c.post("/api/v3/workspace/access-plan", json=payload, headers=HEADERS).status_code == 500
    with app.app_context():
        assert WorkspaceAccessPlanEvent.query.count() == 0
    assert c.post("/api/v3/workspace/access-plan", json=payload, headers=HEADERS).status_code == 201
