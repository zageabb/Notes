"""Persistent scripts, version and approval boundaries."""
import json
from io import BytesIO
import zipfile
from test_dictionary import fixture
from test_ai_operations import note, target, apply
from notes_app.models import AiOperationPlan, Note, db

LIB="/api/v3/scripts/library"
SOURCE='create("Result", "First version")'

def data(**changes):
    return dict(name="Test script",category="Documents",description="Make a result",runtime="bounded",source=SOURCE,assistant_visible=False,archived=False)|changes

def create(c,**changes):
    r=c.post(LIB,json=data(**changes))
    assert r.status_code==201,r.json
    return r.json["script"]

def preview(c,s,source=SOURCE):
    return c.post("/api/v3/scripts/preview",json={"script":source,"note_ids":[],"destination":target(c),"confirm_preview":True,"saved_script":{"id":s["id"],"version":s["version"]}})

def test_versions_and_provenance(tmp_path):
    app=fixture(tmp_path);c=app.test_client()
    s=create(c);url=f"{LIB}/{s['id']}"
    assert "source" not in c.get(LIB).json["scripts"][0]
    assert c.get(url).json["script"]["source"]==SOURCE
    assert c.post(url,json=data(expected_version=1,source='create("Result","Second")')).status_code==201
    assert c.post(url,json=data(expected_version=1)).status_code==409
    assert c.get(url+"/versions/1").json["script"]["source"]==SOURCE
    assert preview(c,s,source='create("Bad","Mismatch")').status_code==409
    with app.app_context():assert AiOperationPlan.query.count()==0 and Note.query.count()==0
    p=preview(c,s)
    assert p.status_code==201,p.json
    assert p.json["plan"]["origin"]["script_id"]==s["id"]
    assert p.json["plan"]["origin"]["script_version"]==1
    assert apply(c,p.json,confirm=False).status_code==400
    assert apply(c,p.json).status_code==200
    assert c.post(url,json=data(expected_version=2,archived=True)).status_code==201
    assert preview(c,s).status_code==409
    assert c.post(url,json=data(expected_version=3)).status_code==201
    assert preview(c,s).status_code==201
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip").data)) as archive:
        saved=json.loads(archive.read("notes.json"))["saved_scripts"]
        assert len(saved)==1 and len(saved[0]["versions"])==4
        assert saved[0]["versions"][0]["source"]==SOURCE
    from notes_app.migrate_postgres import read_snapshot
    rows,_=read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    assert len(rows["notes_saved_script_version"])==4

def test_ai_metadata_opt_in(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client()
    a=create(c,assistant_visible=True,source="PRIVATE_SOURCE")
    b=create(c,name="PRIVATE_NAME")
    create(c,name="ARCHIVED_NAME",assistant_visible=True,archived=True)
    def generate(prompt,**kwargs):
        assert "PRIVATE_SOURCE" not in prompt and "PRIVATE_NAME" not in prompt and "ARCHIVED_NAME" not in prompt
        assert "Make a result" in prompt
        return json.dumps({"script_id":a["id"]})
    monkeypatch.setattr("notes_app.services.ollama_generate",generate)
    req={"instruction":"create a report","confirm_send":True}
    assert c.post(LIB+"/recommend",json=req|{"confirm_send":False}).status_code==400
    r=c.post(LIB+"/recommend",json=req)
    assert r.status_code==200,r.json
    assert r.json["recommendation"]["id"]==a["id"] and "source" not in r.json["recommendation"]
    monkeypatch.setattr("notes_app.services.ollama_generate",lambda *a,**k:json.dumps({"script_id":b["id"]}))
    assert c.post(LIB+"/recommend",json=req).status_code==400
    with app.app_context():assert AiOperationPlan.query.count()==0 and Note.query.count()==0

def test_reject_invalid_and_scope(tmp_path):
    app=fixture(tmp_path);c=app.test_client()
    for invalid in (data(runtime="other"),data(assistant_visible=1),data(source=""),data(unknown=True)):
        assert c.post(LIB,json=invalid).status_code==400
    assert c.get(LIB+"/9999").status_code==404
    assert c.get(LIB).json["scripts"]==[]

def test_legacy_adoption_and_access(tmp_path):
    from test_workspaces import config, HEADERS, URL
    from notes_app import create_app
    c=create_app(config(tmp_path,"legacy")).test_client()
    s=create(c)
    app=create_app(config(tmp_path)); owner=app.test_client()
    assert owner.get(LIB).status_code==401
    assert owner.post(URL,json={"confirm":True},headers=HEADERS).status_code==201
    assert c.get(LIB).status_code==403
    assert owner.get(LIB,headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    assert owner.get(f"{LIB}/{s['id']}",headers=HEADERS).json["script"]["source"]==SOURCE
    assert owner.post(LIB,json=data(),headers={**HEADERS,"Origin":"https://wrong.example.invalid"}).status_code==403

def test_additive_sqlite_upgrade(tmp_path):
    from sqlalchemy import text
    app=fixture(tmp_path); c=app.test_client(); n=note(c)
    with app.app_context():
        db.session.execute(text("DROP TABLE notes_saved_script_version"))
        db.session.execute(text("DROP TABLE notes_saved_script"))
        db.session.commit()
    c=fixture(tmp_path).test_client()
    assert c.get(f"/api/notes/{n['id']}").status_code==200
    assert create(c)["version"]==1
