"""Generated file plans: no host script execution or production data."""
import base64
import hashlib
import json
from io import BytesIO, StringIO
from pathlib import Path
import sys
import zipfile

import pytest

from notes_app import isolated_payload, isolated_runner as runner
from notes_app import generated_files as files
from notes_app.ai_operations import OperationError
from notes_app.models import Attachment, AiOperationPlan, db
from test_isolated_runner import enabled, request, HEADERS
from test_ai_operations import note, apply

def operation(nid=1, name="report.txt", data=b"Generated report"):
    return {"action":"attach","note_id":nid,"filename":name,"data_base64":base64.b64encode(data).decode("ascii")}

def simulate(monkeypatch, ops):
    monkeypatch.setattr(runner,"run",lambda source,snapshot,image:runner.decode_result(json.dumps({"operations":ops}).encode(),0,snapshot))

def preview(c, nid):
    return request(c,"attach(1, 'report.txt', 'Generated report')",[nid])

def test_preview_approval_and_backup(tmp_path,monkeypatch):
    app,c=enabled(tmp_path)
    a=note(c,"Target","Unchanged",headers=HEADERS)
    b=note(c,"Hidden","Other",headers=HEADERS)
    upload=Path(app.config["UPLOAD_FOLDER"])
    original=c.post(f"/api/notes/{a['id']}/attachments",data={"file":(BytesIO(b"original"),"original.txt")},headers=HEADERS).json
    simulate(monkeypatch,[operation(a["id"]),operation(a["id"],"report.pdf",b"%PDF-fixture")])
    r=preview(c,a["id"]);assert r.status_code==201,r.json
    p=r.json
    assert len(list(upload.iterdir()))==1
    op=p["plan"]["operations"][0]
    assert op["sha256"]==hashlib.sha256(b"Generated report").hexdigest()
    with app.app_context():assert Attachment.query.count()==1
    assert apply(c,p,headers=HEADERS,confirm=False).status_code==400
    assert apply(c,p,headers=HEADERS,digest="0"*64).status_code==409
    assert apply(c,p,headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    r=apply(c,p,headers=HEADERS);assert r.status_code==200,r.json
    result=r.json
    assert not result["can_undo"] and "data_base64" not in str(result)
    assert apply(c,p,headers=HEADERS).json==result
    assert len(list(upload.iterdir()))==3
    assert c.get(f"/api/notes/{b['id']}",headers=HEADERS).json["attachments"]==[]
    assert c.get(f"/api/notes/{a['id']}",headers=HEADERS).json["content"]=="Unchanged"
    added=result["result"][0]
    assert c.get(f"/attachments/{added['attachment_id']}",headers=HEADERS).data==b"Generated report"
    assert c.get(f"/attachments/{original['id']}",headers=HEADERS).data==b"original"
    assert c.post(f"/api/v3/ai/plans/{p['id']}/undo",json={"digest":p["digest"],"confirm":True},headers=HEADERS).status_code==409
    with app.app_context():
        assert Attachment.query.count()==3
        row=db.session.get(Attachment,added["attachment_id"])
        assert row.extracted_text=="Generated report"
        assert db.session.get(Attachment,result["result"][1]["attachment_id"]).extracted_text==""
        stored=row.stored_name
    with zipfile.ZipFile(BytesIO(c.get("/export/backup.zip",headers=HEADERS).data)) as z:
        assert z.read("attachments/"+stored)==b"Generated report"
    from notes_app.migrate_postgres import read_snapshot
    rows, hashes=read_snapshot(tmp_path/"notes.db",upload)
    assert hashes[added["attachment_id"]]==added["sha256"]
    assert c.delete(f"/api/attachments/{added['attachment_id']}",headers=HEADERS).status_code==200
    assert c.get(f"/attachments/{original['id']}",headers=HEADERS).data==b"original"

def test_stale_discard_and_pending_migration(tmp_path,monkeypatch):
    app,c=enabled(tmp_path);a=note(c,headers=HEADERS)
    simulate(monkeypatch,[operation(a["id"])])
    p=preview(c,a["id"]).json
    from notes_app.migrate_postgres import read_snapshot
    read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    c.patch(f"/api/notes/{a['id']}",json={"content":"changed"},headers=HEADERS)
    assert apply(c,p,headers=HEADERS).status_code==409
    assert c.post(f"/api/v3/ai/plans/{p['id']}/discard",headers=HEADERS).json["status"]=="discarded"
    with app.app_context():
        assert Attachment.query.count()==0
        assert db.session.get(AiOperationPlan,p["id"]).payload_json==""
    assert not list((tmp_path/"uploads").iterdir())

@pytest.mark.parametrize("ops",[
    [operation(2)], [operation(name="../bad.txt")], [operation(name="bad.exe")],
    [operation(name="bad.txt",data=b"\xff")], [operation(data=b"")],
    [operation(data=b"x"*131073)], [operation(),operation()],
    [operation(),{"action":"update","note_id":1,"content":"Changed"}],
    [operation(name=f"{i}.txt",data=b"x"*100000) for i in range(3)],
    [operation()|{"data_base64":"!!"}],
    [operation()|{"sha256":"0"*64}],
])
def test_refuse_invalid_outputs(ops):
    with pytest.raises(OperationError):
        runner.decode_result(json.dumps({"operations":ops}).encode(),0,{"sources":{"1":{"id":1}},"destination":None})

def test_write_failure_and_retry(tmp_path,monkeypatch):
    app,c=enabled(tmp_path);a=note(c,headers=HEADERS)
    simulate(monkeypatch,[operation(a["id"]),operation(a["id"],"second.txt")])
    p=preview(c,a["id"]).json
    real=files.write_file
    def fail_second(path,data):
        if path.name.endswith("-1.txt"):raise OSError("fixture")
        return real(path,data)
    monkeypatch.setattr(files,"write_file",fail_second)
    assert apply(c,p,headers=HEADERS).status_code==500
    with app.app_context():assert Attachment.query.count()==0
    assert not list((tmp_path/"uploads").iterdir())
    monkeypatch.setattr(files,"write_file",real)
    # Simulate a crash before DB commit: an exact private orphan is reusable.
    path=tmp_path/"uploads"/f"script-{p['id']}-0.txt"
    assert real(path,b"Generated report")
    assert apply(c,p,headers=HEADERS).status_code==200
    assert len(list((tmp_path/"uploads").iterdir()))==2

def test_refuse_changed_or_symlink_orphan(tmp_path):
    path=tmp_path/"file.txt";target=tmp_path/"original"
    target.write_bytes(b"keep")
    path.symlink_to(target)
    with pytest.raises(OSError):files.write_file(path,b"new")
    assert target.read_bytes()==b"keep"
    path.unlink()
    assert files.write_file(path,b"new")
    with pytest.raises(OSError):files.write_file(path,b"changed")
    assert path.read_bytes()==b"new"

def test_payload_fixed_fixture(monkeypatch,capsys):
    monkeypatch.setattr(isolated_payload,"verify_runtime",lambda:None)
    monkeypatch.setattr(sys,"stdin",StringIO(json.dumps({"script":"attach(1, 'report.txt', 'Generated report')",
        "documents":[{"id":1,"title":"Fixture","content":"Body"}]})))
    assert isolated_payload.main()==0
    assert json.loads(capsys.readouterr().out)=={"operations":[operation()]}

def test_commit_failure_retains_bytes_for_safe_retry(tmp_path,monkeypatch):
    from sqlalchemy.exc import SQLAlchemyError
    app,c=enabled(tmp_path);a=note(c,headers=HEADERS)
    simulate(monkeypatch,[operation(a["id"])])
    p=preview(c,a["id"]).json
    def uncertain():
        raise SQLAlchemyError("synthetic uncertain commit")
    with monkeypatch.context() as patch:
        patch.setattr(db.session,"commit",uncertain)
        assert apply(c,p,headers=HEADERS).status_code==500
    assert (tmp_path/"uploads"/f"script-{p['id']}-0.txt").read_bytes()==b"Generated report"
    with app.app_context():assert Attachment.query.count()==0
    assert apply(c,p,headers=HEADERS).status_code==200
    with app.app_context():assert Attachment.query.count()==1

def test_ai_and_bounded_origins_cannot_store_file_plan():
    from notes_app.ai_operations import normalize_operations,validate_stored_operations
    snapshot={"sources":{"1":{"id":1}},"destination":None}
    with pytest.raises(OperationError):
        normalize_operations({"operations":[operation()]},snapshot)
    normalized=files.validate([operation()],snapshot)
    for origin in ({},{"kind":"script","runtime":"bounded"}):
        with pytest.raises(OperationError):
            validate_stored_operations({"snapshot":snapshot,"operations":normalized,"origin":origin})
