import io
import json
import sqlite3
import zipfile

from notes_app import create_app


def fixture(tmp_path):
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'notes.db'}", "UPLOAD_FOLDER": str(tmp_path / "uploads")})


def notebook(c, name):
    return c.post("/api/notebooks", json={"name": name}).json["id"]


def section(c, notebook_id, name, parent=None):
    r = c.post("/api/v3/sections", json={"name": name, "notebook_id": notebook_id, "parent_id": parent})
    assert r.status_code == 201
    return r.json["id"]


def note(c, notebook_id, section_id, title, content="Synthetic body"):
    r = c.post("/api/notes", json=dict(notebook_id=notebook_id, section_id=section_id, title=title, content=content))
    assert r.status_code == 201
    return r.json


def test_deep_section_move_preserves_documents_and_history(tmp_path):
    c = fixture(tmp_path).test_client()
    a, b = notebook(c, "A"), notebook(c, "B")
    root = section(c, a, "Root")
    leaf = root
    for i in range(35):
        leaf = section(c, a, f"Level {i}", leaf)
    target = section(c, b, "Target")
    n = note(c, a, leaf, "Original")
    nid = n["id"]
    attachment = c.post(f"/api/notes/{nid}/attachments", data={"file": (io.BytesIO(b"attachment"), "example.txt")}).json["id"]
    assert c.patch(f"/api/notes/{nid}", json={"content": "New body", "force_revision": True}).status_code == 200
    before = c.get(f"/api/notes/{nid}/versions").json
    other = note(c, a, root, "Trash")["id"]
    c.post(f"/api/notes/{other}/trash")
    archived = note(c, a, root, "Archive")["id"]
    c.post(f"/api/notes/{archived}/archive")
    assert c.patch(f"/api/v3/sections/{root}", json={"notebook_id": a, "parent_id": leaf, "name": "Do not rename"}).status_code == 400
    assert c.patch(f"/api/v3/sections/{root}", json={"notebook_id": a, "parent_id": target}).status_code == 400
    assert c.patch(f"/api/v3/sections/{root}", json={"notebook_id": b, "parent_id": target}).status_code == 200
    tree = {s["id"]: s for s in c.get("/api/v3/sections").json}
    assert tree[root]["name"] == "Root" and tree[root]["parent_id"] == target
    assert tree[leaf]["notebook_id"] == b
    for id_, expected in [(nid, leaf), (other, root), (archived, root)]:
        stored = c.get(f"/api/notes/{id_}").json
        assert stored["notebook_id"] == b and stored["section_id"] == expected
    assert c.get(f"/api/notes/{nid}/versions").json == before
    assert c.get(f"/attachments/{attachment}").data == b"attachment"
    assert c.patch(f"/api/notes/{nid}", json={"notebook_id": a, "section_id": leaf}).status_code == 400
    assert c.patch(f"/api/notes/{nid}", json={"notebook_id": b, "section_id": None, "expected_updated_at": n["updated_at"]}).status_code == 409
    assert c.patch(f"/api/notes/{nid}", json={"notebook_id": a, "section_id": None}).status_code == 200
    assert c.get(f"/api/notes/{nid}").json["content"] == "New body"
    assert c.delete(f"/api/v3/sections/{root}").status_code == 409
    assert c.post("/api/v3/sections", json={"name":"bad", "notebook_id":a,"parent_id":root}).status_code == 400


def test_section_import_search_and_ai(tmp_path, monkeypatch):
    c = fixture(tmp_path).test_client()
    a, b = notebook(c, "A"), notebook(c, "B")
    root = section(c, a, "Root")
    child = section(c, a, "Child", root)
    unrelated = note(c, b, None, "Outside", "private outside needle")
    note(c, a, None, "Outside root", "outside root needle")
    response = c.post("/api/v3/import/markdown", data={"notebook_id": str(a), "section_id": str(child), "files": (io.BytesIO(b"inside needle"), "Imported.md")})
    assert response.status_code == 201 and response.json["section_id"] == child
    nid = response.json["imported"][0]["id"]
    assert c.post("/api/v3/import/markdown", data={"notebook_id": str(b), "section_id": str(child), "files": (io.BytesIO(b"bad"), "Bad.md")}).status_code == 400
    assert [r["id"] for r in c.get(f"/api/search?q=needle&section={root}").json] == [nid]
    assert c.get("/api/search?section=99999").status_code == 400
    captured = []
    monkeypatch.setattr("notes_app.routes.ollama_generate", lambda prompt, **k: captured.append(prompt) or "Synthetic")
    assert c.post("/api/ai/chat", json={"message":"needle","scope":"section","section_id":root,"note_id":unrelated["id"]}).status_code == 200
    assert "inside needle" in captured[0] and "outside" not in captured[0]
    assert c.post("/api/ai/chat", json={"message":"needle","scope":"section","section_id":999999}).status_code == 400
    blob = c.get("/export/backup.zip").data
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        backup = json.loads(z.read("notes.json"))
        assert any(s["id"] == child for s in backup["sections"])
        assert next(n for n in backup["notes"] if n["id"] == nid)["section_id"] == child


def test_reorder_delete_empty_and_legacy_notebook_operations(tmp_path):
    c = fixture(tmp_path).test_client()
    a, b = notebook(c, "A"), notebook(c, "B")
    root = section(c,a,"Root")
    sibling = section(c,a,"Sibling")
    assert c.patch(f"/api/v3/sections/{sibling}", json={"delta":-1,"name":"Renamed"}).status_code == 200
    roots = [s for s in c.get("/api/v3/sections").json if s["notebook_id"] == a]
    assert [s["id"] for s in roots] == [sibling,root]
    assert c.delete(f"/api/v3/sections/{sibling}").status_code == 200
    leaf = section(c,a,"Leaf",root)
    n = note(c,a,leaf,"Legacy")
    assert c.patch(f"/api/notes/{n['id']}", json={"notebook_id":a,"content":"v2 edit"}).json["section_id"] == leaf
    assert c.patch(f"/api/notes/{n['id']}", json={"notebook_id":b}).json["section_id"] is None
    n2 = note(c,a,leaf,"Keep")
    assert c.delete(f"/api/notebooks/{a}").json["moved_notes"] == 1
    inbox = next(n["id"] for n in c.get("/api/notebooks").json if n["name"]=="Inbox")
    assert c.get(f"/api/notes/{n2['id']}").json["section_id"] == leaf
    assert c.get(f"/api/notes/{n2['id']}").json["notebook_id"] == inbox
    assert all(s["notebook_id"]==inbox for s in c.get("/api/v3/sections").json)
    assert c.get("/").status_code == 200


def test_additive_migration_and_restart(tmp_path):
    path = tmp_path / "notes.db"
    with sqlite3.connect(path) as conn:
        conn.execute("CREATE TABLE note (id INTEGER PRIMARY KEY, title VARCHAR(200), content TEXT, image VARCHAR(200))")
        conn.execute("INSERT INTO note VALUES (1, 'Legacy', 'Preserve me', NULL)")
    c = fixture(tmp_path).test_client()
    old = c.get("/api/notes/1").json
    assert old["content"]=="Preserve me" and old["section_id"] is None
    s = section(c,old["notebook_id"],"New")
    assert c.patch("/api/notes/1",json={"section_id":s}).status_code==200
    c2 = fixture(tmp_path).test_client()
    assert c2.get("/api/notes/1").json["section_id"]==s
    assert c2.get("/api/notes/1").json["content"]=="Preserve me"


def test_rename_notebook_document_and_section(tmp_path):
    c = fixture(tmp_path).test_client()
    a, b = notebook(c, "Original"), notebook(c, "Other")
    root = section(c,a,"Root")
    n = note(c,a,root,"Original document")
    assert c.patch(f"/api/notebooks/{a}", json={"name":"other"}).status_code == 409
    assert c.patch(f"/api/notebooks/{a}", json={"name":"Renamed notebook"}).status_code == 200
    assert c.patch(f"/api/v3/sections/{root}", json={"name":"Renamed section"}).status_code == 200
    assert c.patch(f"/api/notes/{n['id']}", json={"title":"Renamed document"}).status_code == 200
    result = c.get(f"/api/notes/{n['id']}").json
    assert result["notebook"]=="Renamed notebook" and result["title"]=="Renamed document" and result["section_id"]==root
    inbox = next(n["id"] for n in c.get("/api/notebooks").json if n["name"]=="Inbox")
    assert c.patch(f"/api/notebooks/{inbox}", json={"name":"Not Inbox"}).status_code == 409
