"""Requires explicitly configured disposable PostgreSQL database; never use production."""
import os
import uuid
from io import BytesIO

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from notes_app import create_app
from notes_app.migrate_postgres import read_snapshot, copy_to_postgres, MigrationError
from test_postgres_migration import seed


@pytest.fixture
def pg_uri():
    raw = os.getenv("NOTES_TEST_POSTGRES_URI")
    if not raw:
        pytest.skip("No isolated NOTES_TEST_POSTGRES_URI supplied")
    url = make_url(raw)
    if url.drivername != "postgresql+psycopg" or not (url.database or "").startswith("notes_test"):
        pytest.fail("Use an explicitly dedicated notes_test* PostgreSQL database with psycopg.")
    engine = create_engine(url, hide_parameters=True)
    schema = "notes_ci_" + uuid.uuid4().hex
    created = False
    try:
        with engine.begin() as conn:
            conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        created = True
        yield url.update_query_dict({"options": f"-csearch_path={schema}"}).render_as_string(hide_password=False)
    finally:
        if created:
            with engine.begin() as conn:
                conn.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
        engine.dispose()


def test_pg_runtime_nested_moves_and_search(pg_uri, tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": pg_uri, "UPLOAD_FOLDER": str(tmp_path / "uploads")})
    c = app.test_client()
    first = c.post("/api/notebooks", json={"name": "One"}).json["id"]
    second = c.post("/api/notebooks", json={"name": "Two"}).json["id"]
    root = c.post("/api/v3/sections", json={"notebook_id": first, "name": "Root"}).json["id"]
    child = c.post("/api/v3/sections", json={"notebook_id": first, "parent_id": root, "name": "Child"}).json["id"]
    n = c.post("/api/notes", json={"notebook_id": first, "section_id": child, "title": "Needle", "content": "one two"}).json
    assert c.get("/api/search?q=one+two").json[0]["id"] == n["id"]
    assert c.patch(f"/api/v3/sections/{root}", json={"notebook_id": first, "parent_id": child}).status_code == 400
    assert c.patch(f"/api/v3/sections/{root}", json={"notebook_id": second, "parent_id": None}).status_code == 200
    assert c.get(f"/api/notes/{n['id']}").json["notebook_id"] == second
    assert c.post("/api/v3/import/markdown", data={"notebook_id": str(second), "section_id": str(child), "files": (BytesIO(b"# new"), "fixture.md")}).status_code == 201
    assert c.get("/export/backup.zip").status_code == 200
    with app.app_context():
        from notes_app.models import db
        db.engine.dispose()


def test_pg_verified_migration_and_identity_sequences(pg_uri, tmp_path, monkeypatch):
    source, uploads, nid, aid = seed(tmp_path)
    old_app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{source}","UPLOAD_FOLDER":str(uploads)})
    old=old_app.test_client()
    from test_ai_operations import propose,apply
    inbox=next(n for n in old.get("/api/notebooks").json if n["name"]=="Inbox")
    plan=propose(old,monkeypatch,[{"action":"create","title":"Migrated plan","content":"Fixture"}],[],{"notebook_id":inbox["id"],"section_id":None})[0].json
    applied=apply(old,plan).json
    rows, hashes = read_snapshot(source, uploads)
    copy_to_postgres(rows, pg_uri)
    with pytest.raises(MigrationError, match="empty"):
        copy_to_postgres(rows, pg_uri)
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": pg_uri, "UPLOAD_FOLDER": str(uploads)})
    c = app.test_client()
    assert c.get(f"/api/notes/{nid}").json["content"] == "needle updated"
    assert apply(c,plan).json==applied
    assert c.get(f"/attachments/{aid}").data == b"example"
    assert c.get(f"/api/notes/{nid}/versions").json[0]["content"] == "needle"
    assert c.get("/api/search?q=needle").json[0]["id"] == nid
    new = c.post("/api/notes", json={"title": "After migration"}).json
    assert new["id"] > nid
    with app.app_context():
        from notes_app.models import db
        db.engine.dispose()


def test_pg_additive_access_plan_schema_and_rehearsal(pg_uri, tmp_path, monkeypatch):
    from test_workspaces import config, HEADERS, URL
    from notes_app.models import db
    settings = {**config(tmp_path), "SQLALCHEMY_DATABASE_URI": pg_uri}
    app = create_app(settings)
    c = app.test_client()
    doc = c.post("/api/notes", json={"title": "Existing document"}, headers=HEADERS).json
    with app.app_context():
        db.session.execute(text("DROP TABLE notes_workspace_access_plan_event"))
        db.session.execute(text("DROP TABLE notes_dictionary_entry"))
        db.session.execute(text("DROP TABLE notes_ste_reference"))
        db.session.execute(text("DROP TABLE notes_ai_operation_plan"))
        db.session.execute(text("DROP TABLE notes_saved_script_version"))
        db.session.execute(text("DROP TABLE notes_saved_script"))
        db.session.commit()
        db.engine.dispose()
    app = create_app(settings)
    c = app.test_client()
    assert c.get(f"/api/notes/{doc['id']}", headers=HEADERS).json["title"] == "Existing document"
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    response = c.post("/api/v3/workspace/access-plan", headers=HEADERS,
                      json={"principal": "future@example.invalid", "role": "editor", "expected_event_id": 0, "confirm": True})
    assert response.status_code == 201 and response.json["active_access"] is False
    dictionary = c.post("/api/v3/dictionary", headers=HEADERS, json={"note_id":doc["id"], "entry":{
        "term":"CT","kind":"abbreviation","part_of_speech":"noun","meaning":"Current transformer",
        "forms":[],"source":"Synthetic fixture","approved":True}})
    assert dictionary.status_code == 201
    assert c.get(f"/api/v3/dictionary?note_id={doc['id']}", headers=HEADERS).json["entries"][0]["term"] == "CT"
    from test_ste import upload, check
    assert upload(c,headers=HEADERS).status_code == 200
    report=check(c,doc["id"],"widget CT",headers=HEADERS)
    assert report.json["counts"] == {"listed_allowed":1,"custom_approved":1}
    from test_ai_operations import propose, apply
    operation=propose(c,monkeypatch,[{"action":"update","note_id":doc["id"],"title":"Renamed"}],[doc["id"]],headers=HEADERS)[0]
    assert operation.status_code==201
    assert apply(c,operation.json,headers=HEADERS).status_code==200
    from test_script_library import data, LIB
    saved=c.post(LIB,json=data(),headers=HEADERS)
    assert saved.status_code==201
    assert c.get(LIB,headers=HEADERS).json["scripts"][0]["id"]==saved.json["script"]["id"]
    assert c.get("/api/notebooks", headers={**HEADERS, "X-UDA-User": "future@example.invalid"}).status_code == 403
    with app.app_context():
        db.engine.dispose()
