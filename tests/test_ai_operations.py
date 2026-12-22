from datetime import datetime, timedelta
from io import BytesIO
import json
import zipfile
import pytest
from sqlalchemy.exc import SQLAlchemyError

from notes_app import create_app
from notes_app.models import AiOperationPlan, Note, NoteRevision, db
from notes_app.migrate_postgres import read_snapshot
from test_dictionary import fixture
from test_workspaces import config, HEADERS, URL as BOOTSTRAP

URL="/api/v3/ai/plans"


def note(c,title="Before",content="Original",headers=None):
    return c.post("/api/notes",json={"title":title,"content":content},headers=headers or {}).json


def target(c,headers=None,name="Target"):
    n=c.post("/api/notebooks",json={"name":name},headers=headers or {}).json
    s=c.post("/api/v3/sections",json={"notebook_id":n["id"],"name":"Section"},headers=headers or {}).json
    return {"notebook_id":n["id"],"section_id":s["id"]}


def propose(c,monkeypatch,ops,ids=(),dest=None,headers=None,confirm=True,section_ids=None):
    calls=[]
    def model(prompt,**kw):
        calls.append(prompt);return json.dumps({"operations":ops})
    monkeypatch.setattr("notes_app.ai_operations.ollama_generate",model)
    response=c.post(URL,json={"note_ids":list(ids),"destination":dest,"instruction":"Test operations","confirm_send":confirm,**({"section_ids":section_ids} if section_ids is not None else {})},headers=headers or {})
    return response,calls


def apply(c,p,headers=None,**override):
    return c.post(URL+"/"+p["id"]+"/apply",json={"digest":p["digest"],"confirm":True,**override},headers=headers or {})


def test_batch_preview_atomic_apply_revision_and_replay(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client()
    a=note(c);b=note(c,"Second","Second original");hidden=note(c,"Other","UNSELECTED_SECRET")
    dest=target(c)
    aid=c.post(f"/api/notes/{a['id']}/attachments",data={"file":(BytesIO(b"attachment secret"),"example.txt")}).json["id"]
    ops=[{"action":"update","note_id":a["id"],"title":"After","content":"Rewritten","move":True},
         {"action":"update","note_id":b["id"],"title":"Renamed"},
         {"action":"create","title":"Created","content":"New Markdown"}]
    r,calls=propose(c,monkeypatch,ops,[a["id"],b["id"]],dest)
    assert r.status_code==201,r.json
    p=r.json
    assert p["status"]=="pending" and p["plan"]["operations"]==ops
    assert c.get(f"/api/notes/{a['id']}").json["title"]=="Before"
    assert "Original" in calls[0] and "UNSELECTED_SECRET" not in calls[0] and "attachment secret" not in calls[0]
    assert apply(c,p,confirm=False).status_code==400
    assert apply(c,p,digest="0"*64).status_code==409
    first=apply(c,p)
    assert first.status_code==200,first.json
    result=first.json
    assert result["status"]=="applied" and "plan" not in result
    assert len(result["result"])==3
    assert apply(c,p).json==result
    after=c.get(f"/api/notes/{a['id']}").json
    assert after["title"]=="After" and after["content"]=="Rewritten" and after["section_id"]==dest["section_id"]
    assert c.get(f"/attachments/{aid}").data==b"attachment secret"
    rev=result["result"][0]["revision_id"]
    assert any(v["id"]==rev and v["content"]=="Original" for v in c.get(f"/api/notes/{a['id']}/versions").json)
    assert c.get(f"/api/notes/{hidden['id']}").json["content"]=="UNSELECTED_SECRET"
    assert c.get(f"/api/notes/{b['id']}").json["title"]=="Renamed"
    with app.app_context():
        assert Note.query.count()==4
        assert AiOperationPlan.query.first().payload_json==""
        assert NoteRevision.query.count()==2
    assert c.post(URL+"/"+p["id"]+"/discard",json={}).status_code==409


def test_stale_source_destination_and_discard(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client();a=note(c);dest=target(c)
    ops=[{"action":"update","note_id":a["id"],"content":"AI changed","move":True}]
    p=propose(c,monkeypatch,ops,[a["id"]],dest)[0].json
    c.patch(f"/api/notes/{a['id']}",json={"content":"Manual edit"})
    assert apply(c,p).status_code==409
    assert c.get(f"/api/notes/{a['id']}").json["content"]=="Manual edit"
    assert c.post(URL+"/"+p["id"]+"/discard",json={}).json["status"]=="discarded"
    assert apply(c,p).status_code==409
    p=propose(c,monkeypatch,ops,[a["id"]],dest)[0].json
    c.patch(f"/api/v3/sections/{dest['section_id']}",json={"name":"New location"})
    assert apply(c,p).status_code==409
    assert c.get(URL+"/"+p["id"]).json["status"]=="pending"


def test_model_allowlist_and_expiry(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client();a=note(c);b=note(c,"Unselected");dest=target(c)
    ops=[{"action":"update","note_id":a["id"],"title":"Proposed"}]
    assert propose(c,monkeypatch,ops,[a["id"]],confirm=False)[0].status_code==400
    for bad in [
        [{"action":"delete","note_id":a["id"]}],
        [{"action":"update","note_id":b["id"],"content":"bad"}],
        [{"action":"update","note_id":a["id"],"notebook_id":dest["notebook_id"]}],
        ops+ops,
        [{"action":"update","note_id":True,"content":"bad"}],
        [{"action":"create","title":"New","content":"Text"}],
    ]:
        assert propose(c,monkeypatch,bad,[a["id"]])[0].status_code==400
    assert c.get(URL).json["plans"]==[]
    p=propose(c,monkeypatch,[{"action":"create","title":"New","content":"Text"}],[],dest)[0].json
    with app.app_context():
        plan=db.session.get(AiOperationPlan,p["id"]);plan.expires_at=datetime.utcnow()-timedelta(seconds=1);db.session.commit()
    assert c.get(URL+"/"+p["id"]).json["status"]=="expired"
    assert "plan" not in c.get(URL+"/"+p["id"]).json
    assert apply(c,p).status_code==409
    assert propose(c,monkeypatch,[{"action":"create","title":"New","content":"Text"}],[],dest)[0].status_code==201
    with app.app_context():
        assert db.session.get(AiOperationPlan,p["id"]).payload_json==""


def test_batch_rolls_back_on_database_error(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client();a=note(c);dest=target(c)
    p=propose(c,monkeypatch,[{"action":"create","title":"New","content":"Text"},
                             {"action":"update","note_id":a["id"],"content":"Changed"}],[a["id"]],dest)[0].json
    def fail(*a,**k):raise SQLAlchemyError("synthetic failure")
    monkeypatch.setattr("notes_app.ai_operations.snapshot_note",fail)
    assert apply(c,p).status_code==500
    with app.app_context():
        assert Note.query.count()==1 and NoteRevision.query.count()==0
        assert db.session.get(AiOperationPlan,p["id"]).status=="pending"


def test_adoption_upgrade_backup_migration(tmp_path,monkeypatch):
    old=fixture(tmp_path);c=old.test_client();a=note(c)
    with old.app_context():
        db.session.execute(db.text("DROP TABLE notes_ai_operation_plan"));db.session.commit()
    c=fixture(tmp_path).test_client()
    p=propose(c,monkeypatch,[{"action":"update","note_id":a["id"],"title":"New"}],[a["id"]])[0].json
    app=create_app(config(tmp_path));owner=app.test_client()
    assert owner.get(URL).status_code==401
    assert owner.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    assert owner.get(URL+"/"+p["id"],headers=HEADERS).json["status"]=="discarded"
    assert owner.get(URL+"/"+p["id"],headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    p2=propose(owner,monkeypatch,[{"action":"update","note_id":a["id"],"title":"New"}],[a["id"]],headers=HEADERS)[0].json
    assert apply(owner,p2,headers=HEADERS).status_code==200
    with zipfile.ZipFile(BytesIO(owner.get("/export/backup.zip",headers=HEADERS).data)) as z:
        audit=json.loads(z.read("notes.json"))["ai_operation_audit"]
        assert len(audit)==2 and all("plan" not in item for item in audit)
    rows,_=read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    assert len(rows["notes_ai_operation_plan"])==2
    assert all(r["workspace_id"]==rows["notes_workspace"][0]["id"] for r in rows["notes_ai_operation_plan"])


def test_concurrent_edit_during_generation_and_hidden_scope(tmp_path,monkeypatch):
    app=create_app(config(tmp_path));c=app.test_client()
    assert c.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    a=note(c,headers=HEADERS)
    with app.app_context():
        from notes_app.models import Notebook
        hidden=Notebook(name="Unassigned hidden notebook")
        db.session.add(hidden);db.session.flush()
        h=Note(title="Hidden",content="SECRET",notebook_id=hidden.id)
        db.session.add(h);db.session.commit();hid=h.id
    r,calls=propose(c,monkeypatch,[{"action":"update","note_id":hid,"title":"Bad"}],[hid],headers=HEADERS)
    assert r.status_code==409 and not calls
    def concurrent(prompt,**kw):
        other=app.test_client()
        assert other.patch(f"/api/notes/{a['id']}",json={"content":"Concurrent edit"},headers=HEADERS).status_code==200
        return json.dumps({"operations":[{"action":"update","note_id":a["id"],"title":"AI"}]})
    monkeypatch.setattr("notes_app.ai_operations.ollama_generate",concurrent)
    result=c.post(URL,json={"note_ids":[a["id"]],"destination":None,"instruction":"Rename","confirm_send":True},headers=HEADERS)
    assert result.status_code==409
    assert c.get(URL,headers=HEADERS).json["plans"]==[]


def undo(c,p,**override):
    return c.post(URL+"/"+p["id"]+"/undo",json={"digest":p["digest"],"confirm":True,**override})


def test_recursive_section_move_and_rename(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client()
    src=target(c);dst=target(c,name="Other notebook")
    child=c.post("/api/v3/sections",json={"notebook_id":src["notebook_id"],"parent_id":src["section_id"],"name":"Child"}).json
    a=note(c,"Nested","PRIVATE BODY")
    c.patch(f"/api/notes/{a['id']}",json={"notebook_id":src["notebook_id"],"section_id":child["id"]})
    archived=note(c,"Archived","PRIVATE ARCHIVED")
    trashed=note(c,"Trashed","PRIVATE TRASH")
    for n,action in ((archived,"archive"),(trashed,"trash")):
        c.patch(f"/api/notes/{n['id']}",json={"notebook_id":src["notebook_id"],"section_id":child["id"]})
        assert c.post(f"/api/notes/{n['id']}/{action}",json={}).status_code==200
    ops=[{"action":"section_create","name":"New section"},{"action":"section_update","section_id":src["section_id"],"name":"Moved","move":True}]
    r,calls=propose(c,monkeypatch,ops,dest=dst,section_ids=[src["section_id"]])
    assert r.status_code==201,r.json
    p=r.json
    tree=p["plan"]["snapshot"]["sections"][str(src["section_id"])]
    assert len(tree["sections"])==2 and tree["documents"][0]["id"]==a["id"]
    assert all(secret not in calls[0] for secret in ["PRIVATE BODY","PRIVATE ARCHIVED","PRIVATE TRASH"])
    result=apply(c,p)
    assert result.status_code==200,result.json
    from notes_app.models import Section
    with app.app_context():
        root=db.session.get(Section,src["section_id"])
        assert (root.name,root.notebook_id,root.parent_id)==("Moved",dst["notebook_id"],dst["section_id"])
        assert db.session.get(Section,child["id"]).notebook_id==dst["notebook_id"]
        assert db.session.get(Note,a["id"]).notebook_id==dst["notebook_id"]
        assert db.session.get(Note,archived["id"]).archived and db.session.get(Note,archived["id"]).notebook_id==dst["notebook_id"]
        assert db.session.get(Note,trashed["id"]).deleted_at and db.session.get(Note,trashed["id"]).notebook_id==dst["notebook_id"]
        assert NoteRevision.query.filter_by(id=result.json["result"][1]["recovery"][0]["revision_id"],note_id=a["id"],content="PRIVATE BODY",section_id=child["id"]).count()==1
    assert result.json["can_undo"] is False
    assert undo(c,p).status_code==409
    assert apply(c,p).json==result.json


def test_section_stale_and_cycle(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client();src=target(c);dst=target(c,name="Other notebook")
    child=c.post("/api/v3/sections",json={"notebook_id":src["notebook_id"],"parent_id":src["section_id"],"name":"Child"}).json
    ops=[{"action":"section_update","section_id":src["section_id"],"move":True}]
    r,calls=propose(c,monkeypatch,ops,dest={"notebook_id":src["notebook_id"],"section_id":child["id"]},section_ids=[src["section_id"]])
    assert r.status_code==400 and not calls
    r,calls=propose(c,monkeypatch,ops,dest=dst,section_ids=[src["section_id"],child["id"]])
    assert r.status_code==400 and not calls
    p=propose(c,monkeypatch,ops,dest=dst,section_ids=[src["section_id"]])[0].json
    c.patch(f"/api/v3/sections/{child['id']}",json={"name":"Changed child"})
    assert apply(c,p).status_code==409


def test_merge_split_and_atomic_undo(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client();a=note(c);b=note(c,"Second");d=note(c,"Third");dst=target(c)
    ops=[{"action":"merge","source_ids":[a["id"],b["id"]],"title":"Combined","content":"merged"},
         {"action":"split","source_ids":[a["id"]],"title":"Part 1","content":"one"},
         {"action":"split","source_ids":[a["id"]],"title":"Part 2","content":"two"},
         {"action":"update","note_id":d["id"],"title":"Edited","move":True}]
    ids=[a["id"],b["id"],d["id"]]
    assert propose(c,monkeypatch,[ops[1]],ids,dst)[0].status_code==400
    assert propose(c,monkeypatch,[ops[0],{"action":"update","note_id":a["id"],"title":"Bad"}],ids,dst)[0].status_code==400
    p=propose(c,monkeypatch,ops,ids,dst)[0].json
    result=apply(c,p).json
    assert result["can_undo"] and len(result["result"])==4
    assert c.get(f"/api/notes/{a['id']}").json["title"]=="Before"
    assert undo(c,p,confirm=False).status_code==400
    response=undo(c,p)
    assert response.status_code==200,response.json
    assert response.json["status"]=="undone"
    assert undo(c,p).json==response.json
    assert apply(c,p).json==response.json
    assert c.get(f"/api/notes/{d['id']}").json["title"]=="Third"
    assert c.get(f"/api/notes/{d['id']}").json["section_id"]==d["section_id"]
    assert len(c.get("/api/search?view=trash").json)==3


def test_undo_conflict_is_atomic(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client();a=note(c);b=note(c,"Second");dst=target(c)
    p=propose(c,monkeypatch,[{"action":"update","note_id":a["id"],"title":"New"},
        {"action":"update","note_id":b["id"],"title":"New second"}],[a["id"],b["id"]],dst)[0].json
    assert apply(c,p).status_code==200
    c.patch(f"/api/notes/{b['id']}",json={"content":"Later edit"})
    assert undo(c,p).status_code==409
    assert c.get(f"/api/notes/{a['id']}").json["title"]=="New"
