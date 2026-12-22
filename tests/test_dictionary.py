from io import BytesIO
import json
import zipfile

from notes_app import create_app
from notes_app.models import db, DictionaryEntry, Note, Notebook
from notes_app.migrate_postgres import read_snapshot

URL = "/api/v3/dictionary"


def values(term="PCB", meaning="Printed circuit board", **kwargs):
    return {"term": term, "kind": "abbreviation", "part_of_speech": "noun", "meaning": meaning,
            "forms": [], "source": "Local engineering glossary", "approved": True, **kwargs}


def fixture(tmp_path):
    return create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path/'notes.db'}",
                       "UPLOAD_FOLDER": str(tmp_path/"uploads")})


def add(c, note_id=None, headers=None, **kwargs):
    return c.post(URL, json={"note_id": note_id, "entry": values(**kwargs)}, headers=headers or {})


def test_dictionary_crud_scope_duplicate_and_stale(tmp_path):
    app=fixture(tmp_path); c=app.test_client()
    n=c.post("/api/notes",json={"title":"Electrical inspection","content":"PCB"}).json
    d=add(c, approved=False).json
    assert d["version"]==1 and not d["approved"]
    assert add(c, term="pcb").status_code==409
    assert add(c, term="PCB",part_of_speech="verb",kind="term",meaning="A separate sense").status_code==201
    doc=add(c, n["id"],meaning="Document-specific definition").json
    assert doc["note_id"]==n["id"]
    assert c.get(URL+"?q=printed").json["entries"][0]["id"]==d["id"]
    assert len(c.get(URL).json["entries"])==2
    assert c.get(URL+f"?note_id={n['id']}").json["entries"]==[doc]
    assert c.get(URL+"?note_id=99999").status_code==404
    assert add(c,n["id"],term="bad\x00").status_code==400
    assert add(c,n["id"],term="Test",forms=["test"]).status_code==400
    edit=c.patch(f"{URL}/{d['id']}",json={**values(forms=["PCBs"]), "expected_version":1})
    assert edit.status_code==200 and edit.json["approved"] and edit.json["version"]==2
    assert c.get(URL+"?q=PCBs").json["entries"][0]["id"]==d["id"]
    assert c.patch(f"{URL}/{d['id']}",json={**values(), "expected_version":1}).status_code==409
    assert c.delete(f"{URL}/{d['id']}",json={"expected_version":2,"confirm":False}).status_code==400
    assert c.delete(f"{URL}/{d['id']}",json={"expected_version":1,"confirm":True}).status_code==409
    assert c.delete(f"{URL}/{d['id']}",json={"expected_version":2,"confirm":True}).status_code==200
    assert c.post(f"/api/notes/{n['id']}/trash").status_code==200
    assert add(c,n["id"],term="Other").status_code==409
    assert c.delete(f"/api/notes/{n['id']}").status_code==200
    with app.app_context():
        assert db.session.get(DictionaryEntry,doc["id"]) is None


def test_import_export_atomic_and_backup(tmp_path):
    c=fixture(tmp_path).test_client()
    assert add(c).status_code==201
    payload=c.get(URL+"/export").json
    assert payload["format"]=="notes-custom-dictionary-v1" and payload["entries"][0]["approved"]
    def imported(entries):
        return c.post(URL+"/import",json={"note_id":None,"dictionary":{"format":"notes-custom-dictionary-v1","entries":entries}})
    assert imported([values("NEW","New term"),values()]).status_code==409
    assert len(c.get(URL).json["entries"])==1
    r=imported([values("CT","Current transformer")])
    assert r.status_code==201 and not r.json["entries"][0]["approved"]
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip").data)) as backup:
        items=json.loads(backup.read("notes.json"))["custom_dictionary"]
        assert len(items)==2 and items[0]["term"]=="PCB"


def test_dictionary_ai_opt_in_and_override(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client()
    n=c.post("/api/notes",json={"title":"Inspection","content":"Inspect PCB and CT."}).json["id"]
    other=c.post("/api/notes",json={"title":"Other","content":"PCB"}).json["id"]
    add(c,meaning="LIBRARY_DEFINITION",forms=["Circuit board"])
    add(c,n,meaning="DOCUMENT_DEFINITION")
    add(c,other,meaning="OTHER_DOCUMENT_SECRET")
    add(c,term="CT",meaning="UNAPPROVED_SECRET",approved=False)
    calls=[]
    def model(prompt,**kwargs):
        calls.append(prompt)
        return "Fixture model answer"
    monkeypatch.setattr("notes_app.routes.ollama_generate",model)
    monkeypatch.setattr("notes_app.services.ollama_generate",model)
    r=c.post("/api/ai/chat",json={"message":"PCB meaning", "note_id":n,"include_dictionary":True})
    assert r.status_code==200 and r.json["dictionary_references"][0]["scope"]=="document"
    assert "DOCUMENT_DEFINITION" in calls[-1] and "LIBRARY_DEFINITION" not in calls[-1]
    assert "OTHER_DOCUMENT_SECRET" not in calls[-1] and "UNAPPROVED_SECRET" not in calls[-1]
    r=c.post("/api/ai/chat",json={"message":"Circuit board meaning", "note_id":n,"include_dictionary":True})
    assert r.json["dictionary_references"][0]["scope"]=="document"
    r=c.post("/api/ai/chat",json={"message":"PCB meaning","note_id":n,"include_dictionary":False})
    assert "dictionary_references" not in r.json and "DOCUMENT_DEFINITION" not in calls[-1]
    c.post("/api/ai/chat",json={"message":"PCB meaning","note_id":n,"scope":"knowledge","include_dictionary":True})
    assert "DOCUMENT_DEFINITION" not in calls[-1] and "LIBRARY_DEFINITION" not in calls[-1]
    r=c.post("/api/ai/skill",json={"note_id":n,"skill":"rewrite","include_dictionary":True})
    assert r.json["kind"]=="content" and r.json["dictionary_references"][0]["term"]=="PCB"
    assert c.get(f"/api/notes/{n}").json["content"]=="Inspect PCB and CT."


def test_additive_upgrade_adoption_and_migration(tmp_path):
    from test_workspaces import config, HEADERS, URL as BOOTSTRAP
    old=fixture(tmp_path)
    c=old.test_client()
    note=c.post("/api/notes",json={"title":"Existing","content":"Legacy"}).json["id"]
    with old.app_context():
        db.session.execute(db.text("DROP TABLE notes_dictionary_entry"))
        db.session.commit()
    c=fixture(tmp_path).test_client()
    assert c.get(f"/api/notes/{note}").json["content"]=="Legacy"
    assert add(c).status_code==201
    assert add(c,note,term="CT").status_code==201
    app=create_app(config(tmp_path)); owner=app.test_client()
    assert owner.get(URL).status_code==401
    assert owner.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    assert owner.get(URL,headers=HEADERS).json["entries"][0]["term"]=="PCB"
    assert owner.get(URL+f"?note_id={note}",headers=HEADERS).json["entries"][0]["term"]=="CT"
    assert owner.get(URL,headers={**HEADERS,"X-UDA-User":"not-owner@example.invalid"}).status_code==403
    assert owner.post(URL,json={"note_id":None,"entry":values("NEW")},headers={**HEADERS,"Origin":"https://wrong.example.invalid"}).status_code==403
    rows,_=read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    assert len(rows["notes_dictionary_entry"])==2
    assert all(e["workspace_id"]==rows["notes_workspace"][0]["id"] for e in rows["notes_dictionary_entry"])


def test_owner_scopes_dictionary_document_entries(tmp_path):
    from test_workspaces import config, HEADERS, URL as BOOTSTRAP
    app=create_app(config(tmp_path));c=app.test_client()
    assert c.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    with app.app_context():
        from notes_app.dictionary import validate_fields, scope_key
        from notes_app.models import Workspace
        hidden=Notebook(name="Hidden")
        db.session.add(hidden);db.session.flush()
        n=Note(title="Hidden note",notebook_id=hidden.id);db.session.add(n);db.session.flush()
        e=DictionaryEntry(workspace_id=Workspace.query.first().id,note_id=n.id,scope_key=scope_key(None,n.id),**validate_fields(values("CANARY")))
        db.session.add(e);db.session.commit()
        nid,eid=n.id,e.id
    assert c.get(URL+f"?note_id={nid}",headers=HEADERS).status_code==404
    assert c.patch(f"{URL}/{eid}",json={**values(),"expected_version":1},headers=HEADERS).status_code==404
    assert c.delete(f"{URL}/{eid}",json={"confirm":True,"expected_version":1},headers=HEADERS).status_code==404
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip",headers=HEADERS).data)) as backup:
        assert b"CANARY" not in backup.read("notes.json")

def test_dictionary_pagination_and_word_boundaries(tmp_path):
    from notes_app.dictionary import has_phrase
    c=fixture(tmp_path).test_client()
    rows=[values(f"TERM-{n}", "Fixture") for n in range(101)]
    r=c.post(URL+"/import",json={"note_id":None,"dictionary":{"format":"notes-custom-dictionary-v1","entries":rows}})
    assert r.status_code==201
    page=c.get(URL).json
    assert len(page["entries"])==100 and page["next_after"]
    page2=c.get(URL+"?after="+str(page["next_after"])).json
    assert len(page2["entries"])==1 and page2["next_after"] is None
    assert has_phrase("pcb, ct", "pcb") and not has_phrase("pcbs", "pcb")
    assert has_phrase("check printed circuit board.", "printed circuit board")
