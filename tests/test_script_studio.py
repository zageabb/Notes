"""Script Studio tests: bounded interpreter, owner scope and immutable approval."""
from hashlib import sha256
from io import BytesIO
import json
import zipfile

import pytest

from notes_app import create_app
from notes_app.models import Note, NoteRevision, AiOperationPlan, db
from notes_app.script_studio import interpret, ScriptError
from notes_app.ai_operations import OperationError
from test_ai_operations import note, target, apply, undo
from test_dictionary import fixture
from test_workspaces import config, HEADERS, URL as BOOTSTRAP

PREVIEW="/api/v3/scripts/preview"
DRAFT="/api/v3/scripts/draft"


def preview(c,script,ids=(),dest=None,headers=None,confirm=True):
    return c.post(PREVIEW,json={"script":script,"note_ids":list(ids),"destination":dest,"confirm_preview":confirm},headers=headers or {})


def test_script_preview_apply_undo_and_provenance(tmp_path,monkeypatch):
    app=fixture(tmp_path);c=app.test_client()
    a=note(c,"Original","OLD first\nOLD second");hidden=note(c,"Unselected","PRIVATE")
    dst=target(c)
    aid=c.post(f"/api/notes/{a['id']}/attachments",data={"file":(BytesIO(b"attachment"),"original.txt")}).json["id"]
    def no_ai(*args,**kw):pytest.fail("Manual preview must not contact model")
    monkeypatch.setattr("notes_app.services.ollama_generate",no_ai)
    monkeypatch.setattr("notes_app.ai_operations.ollama_generate",no_ai)
    script='''for doc in documents:
    body = doc["content"].replace("OLD", "NEW")
    if body != doc["content"]:
        update(doc["id"], content=body, title=f"Updated {doc['title']}", move=True)
        create("Extract", "\\n".join(body.splitlines()[:1]))
'''
    assert preview(c,script,[a["id"]],dst,confirm=False).status_code==400
    r=preview(c,script,[a["id"]],dst)
    assert r.status_code==201,r.json
    p=r.json
    assert p["plan"]["origin"]["script_sha256"]==sha256(script.encode()).hexdigest()
    assert "PRIVATE" not in str(p)
    assert c.get(f"/api/notes/{a['id']}").json["content"]=="OLD first\nOLD second"
    with app.app_context():assert Note.query.count()==2 and NoteRevision.query.count()==0
    assert apply(c,p,confirm=False).status_code==400
    assert apply(c,p,digest="9"*64).status_code==409
    r=apply(c,p);assert r.status_code==200,r.json
    assert r.json["result"][0]["origin"]==p["plan"]["origin"]
    assert c.get(f"/api/notes/{a['id']}").json["content"]=="NEW first\nNEW second"
    assert c.get(f"/attachments/{aid}").data==b"attachment"
    assert c.get(f"/api/notes/{hidden['id']}").json["content"]=="PRIVATE"
    assert apply(c,p).json==r.json
    assert undo(c,p).json["status"]=="undone"
    assert c.get(f"/api/notes/{a['id']}").json["content"]=="OLD first\nOLD second"
    assert c.get(f"/api/notes/{a['id']}").json["title"]=="Original"
    with app.app_context():
        record=db.session.get(AiOperationPlan,p["id"])
        assert record.payload_json==""
        assert record.result_json and script not in record.result_json
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip").data)) as archive:
        audit=json.loads(archive.read("notes.json"))["ai_operation_audit"]
        assert audit[0]["result"][0]["origin"]==p["plan"]["origin"]
    from notes_app.migrate_postgres import read_snapshot
    rows,_=read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    assert len(rows["notes_ai_operation_plan"])==1


@pytest.mark.parametrize("script",[
    "import os",
    "open('/etc/passwd')",
    "__import__('os')",
    "create('x', documents.__class__)",
    "create('x', documents[0]['content'].__class__)",
    "def f():\n    pass",
    "while True:\n    pass",
    "create('x', 'a' * 1000000000)",
    "[x for x in documents]",
    "documents[0]['title'] = 'overwrite'",
    "documents = []",
    "create('x', 'a'.replace('', 'b' + 'c'))\ninvalid()",
    "create('x', 'a')\ncreate('y', 'b')\nopen('no')",
    "update(999999,content='no')",
    "create('x','y')\ncreate('x','y')\n" + "\n".join("create('x','y')" for _ in range(19)),
])
def test_fail_closed_no_plan_or_document_writes(tmp_path,script):
    app=fixture(tmp_path);c=app.test_client();a=note(c);dst=target(c)
    r=preview(c,script,[a["id"]],dst)
    assert r.status_code==400,r.json
    with app.app_context():
        assert Note.query.count()==1 and AiOperationPlan.query.count()==0


def test_bounded_resources_and_text_methods():
    snapshot={"sources":{"1":{"id":1,"title":"Title","content":"a"*24000}},"destination":{"notebook_id":1}}
    for script in [
        'create("x", documents[0]["content"].replace("a", "a"*3))',
        'create("x", documents[0]["content"].replace("a", "aaaa"))',
        'for a in documents[0]["content"].split(""):\n    pass',
        'for a in ("x"*3):\n    pass',
        'for a in '+str(["x"]*100)+':\n    for b in '+str(["x"]*100)+':\n        pass',
        'create("x", f"{documents[0]:>1000000000}")',
        'create("x", documents[0]["content"].join(["a","b","c"]))',
    ]:
        with pytest.raises(OperationError):interpret(script,snapshot)
    ops=interpret('if len(documents) == 1 and documents[0]["title"].startswith("T"):\n    create("Summary", documents[0]["title"].lower().strip())',snapshot)
    assert ops[0]["content"]=="title"


def test_stale_preview_conflict_and_discard(tmp_path):
    app=fixture(tmp_path);c=app.test_client();a=note(c)
    p=preview(c,'update(documents[0]["id"], content="New")',[a["id"]]).json
    c.patch(f"/api/notes/{a['id']}",json={"content":"Manual change"})
    assert apply(c,p).status_code==409
    assert c.get(f"/api/notes/{a['id']}").json["content"]=="Manual change"
    assert c.post("/api/v3/ai/plans/"+p["id"]+"/discard",json={}).status_code==200


def test_owner_gate_and_draft_no_document_context(tmp_path,monkeypatch):
    app=create_app(config(tmp_path));c=app.test_client()
    assert c.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    a=note(c,"Hidden sensitive title","SENSITIVE BODY",headers=HEADERS)
    dst=target(c,headers=HEADERS)
    assert preview(c,'create("x","y")',[],dst).status_code in (401,403)
    assert preview(c,'create("x","y")',[],dst,headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    p=preview(c,'update(documents[0]["id"],content="New")',[a["id"]],headers=HEADERS)
    assert p.status_code==201,p.json
    captured=[]
    def model(prompt,system=""):
        captured.append(prompt)
        return 'create("Draft", "# Draft")'
    monkeypatch.setattr("notes_app.services.ollama_generate",model)
    assert c.post(DRAFT,json={"instruction":"Draft a note","confirm_send":False},headers=HEADERS).status_code==400
    assert not captured
    r=c.post(DRAFT,json={"instruction":"Draft a note","confirm_send":True},headers=HEADERS)
    assert r.status_code==200,r.json
    assert "SENSITIVE BODY" not in captured[0] and "Hidden sensitive title" not in captured[0]
    assert r.json["script"]=='create("Draft", "# Draft")'
    with app.app_context():assert Note.query.count()==1 and AiOperationPlan.query.count()==1
    monkeypatch.setattr("notes_app.services.ollama_generate",lambda *args,**kw:"import os")
    assert c.post(DRAFT,json={"instruction":"Draft a note","confirm_send":True},headers=HEADERS).status_code==400
