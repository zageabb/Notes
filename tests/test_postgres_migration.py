"""Offline migration tests run in ordinary ForgeBridge; live PG tests are opt-in."""
from io import BytesIO
import hashlib
import sqlite3

import pytest
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.schema import CreateTable

from notes_app import create_app
from notes_app.migrate_postgres import MigrationError, read_snapshot, copy_to_postgres
from notes_app.models import db, Note


def seed(tmp_path):
    source = tmp_path / "source.db"
    uploads = tmp_path / "uploads"
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{source}", "UPLOAD_FOLDER": str(uploads)})
    c = app.test_client()
    nb = c.post("/api/notebooks", json={"name": "Fixture"}).json["id"]
    root = c.post("/api/v3/sections", json={"notebook_id": nb, "name": "Parent"}).json["id"]
    child = c.post("/api/v3/sections", json={"notebook_id": nb, "parent_id": root, "name": "Child"}).json["id"]
    n = c.post("/api/notes", json={"notebook_id": nb, "section_id": child, "title": "Unicode α", "content": "needle", "tags": ["fixture"]}).json
    c.patch(f"/api/notes/{n['id']}", json={"content": "needle updated", "pinned": True, "force_revision": True})
    r = c.post(f"/api/notes/{n['id']}/attachments", data={"file": (BytesIO(b"example"), "fixture.txt")})
    assert r.status_code == 201
    return source, uploads, n["id"], r.json["id"]


def test_postgres_ddl_preserves_sqlite_id_range():
    pg = str(CreateTable(Note.__table__).compile(dialect=postgresql.dialect()))
    sq = str(CreateTable(Note.__table__).compile(dialect=sqlite.dialect()))
    assert "BIGSERIAL" in pg and "notebook_id BIGINT" in pg
    assert "id INTEGER" in sq


def test_read_only_dry_run_validates_and_preserves_values(tmp_path):
    source, uploads, nid, aid = seed(tmp_path)
    before = hashlib.sha256(source.read_bytes()).hexdigest()
    rows, hashes = read_snapshot(source, uploads)
    assert hashlib.sha256(source.read_bytes()).hexdigest() == before
    assert rows["note"][0]["id"] == nid and rows["note"][0]["pinned"] is True
    assert rows["note"][0]["content"] == "needle updated"
    assert rows["note_revision"][0]["content"] == "needle"
    assert rows["section"][1]["parent_id"] == rows["section"][0]["id"]
    assert hashes[aid] == hashlib.sha256(b"example").hexdigest()
    assert len(rows["note_tags"]) == 1
    with pytest.raises(MigrationError, match="postgresql"):
        copy_to_postgres(rows, "sqlite:///:memory:")


@pytest.mark.parametrize("corruption", ["orphan", "cycle", "nul", "missing_attachment", "size_mismatch"])
def test_migration_rejects_incompatible_source(tmp_path, corruption):
    source, uploads, nid, aid = seed(tmp_path)
    with sqlite3.connect(source) as conn:
        if corruption == "orphan":
            conn.execute("UPDATE note SET notebook_id=999999")
        elif corruption == "cycle":
            conn.execute("UPDATE section SET parent_id=id")
        elif corruption == "nul":
            conn.execute("UPDATE note SET content=?", ("bad\0text",))
        elif corruption == "missing_attachment":
            for path in uploads.iterdir(): path.unlink()
        elif corruption == "size_mismatch":
            for path in uploads.iterdir(): path.write_bytes(b"changed size")
    with pytest.raises(MigrationError):
        read_snapshot(source, uploads)
