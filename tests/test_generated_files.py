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
from test_ai_operations import note, apply, target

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
    assert result["can_undo"] and "data_base64" not in str(result)
    assert apply(c,p,headers=HEADERS).json==result
    assert len(list(upload.iterdir()))==3
    assert c.get(f"/api/notes/{b['id']}",headers=HEADERS).json["attachments"]==[]
    assert c.get(f"/api/notes/{a['id']}",headers=HEADERS).json["content"]=="Unchanged"
    added=result["result"][0]
    assert c.get(f"/attachments/{added['attachment_id']}",headers=HEADERS).data==b"Generated report"
    assert c.get(f"/attachments/{original['id']}",headers=HEADERS).data==b"original"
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
    assert c.get(f"/api/v3/ai/plans/{p['id']}/files/0",headers=HEADERS).data==b"Generated report"
    assert c.get(f"/api/v3/ai/plans/{p['id']}/files/0",headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    # A later edit and ordinary attachment must survive file-plan undo.
    c.patch(f"/api/notes/{a['id']}",json={"content":"Later edit"},headers=HEADERS)
    later=c.post(f"/api/notes/{a['id']}/attachments",data={"file":(BytesIO(b"later"),"later.txt")},headers=HEADERS).json
    assert undo_file(c,p,headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    assert undo_file(c,p,confirm=False).status_code==400
    assert undo_file(c,p,digest="0"*64).status_code==409
    undone=undo_file(c,p)
    assert undone.status_code==200,undone.json
    assert undone.json["status"]=="undone" and not undone.json["cleanup_pending"]
    assert undo_file(c,p).json==undone.json
    assert len(list(upload.iterdir()))==2
    assert c.get(f"/api/notes/{a['id']}",headers=HEADERS).json["content"]=="Later edit"
    assert c.get(f"/attachments/{original['id']}",headers=HEADERS).data==b"original"
    assert c.get(f"/attachments/{later['id']}",headers=HEADERS).data==b"later"
    assert c.get(f"/api/v3/ai/plans/{p['id']}/files/0",headers=HEADERS).status_code==404
    rows, hashes=read_snapshot(tmp_path/"notes.db",upload)
    assert added["attachment_id"] not in hashes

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
    [operation(),{"action":"section_create","name":"bad"}],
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


def undo_file(c,p,headers=HEADERS,**override):
    return c.post(f"/api/v3/ai/plans/{p['id']}/undo",json={"digest":p["digest"],"confirm":True,**override},headers=headers)


def applied_files(tmp_path,monkeypatch,two=False):
    app,c=enabled(tmp_path);a=note(c,headers=HEADERS)
    ops=[operation(a["id"])]
    if two:ops.append(operation(a["id"],"second.txt",b"second"))
    simulate(monkeypatch,ops)
    p=preview(c,a["id"]).json
    result=apply(c,p,headers=HEADERS)
    assert result.status_code==200,result.json
    return app,c,a,p,result.json


@pytest.mark.parametrize("bad",["changed","missing","symlink","renamed_record"])
def test_file_undo_checks_all_receipts_before_detaching(tmp_path,monkeypatch,bad):
    app,c,a,p,r=applied_files(tmp_path,monkeypatch,two=True)
    root=Path(app.config["UPLOAD_FOLDER"])
    first=root/f"script-{p['id']}-0.txt"
    second=root/f"script-{p['id']}-1.txt"
    if bad=="changed":second.write_bytes(b"change")
    elif bad=="missing":second.unlink()
    elif bad=="symlink":
        second.unlink();second.symlink_to(first)
    else:
        with app.app_context():
            row=db.session.get(Attachment,r["result"][1]["attachment_id"])
            row.original_name="different.txt";db.session.commit()
    assert undo_file(c,p).status_code==409
    assert first.read_bytes()==b"Generated report"
    with app.app_context():assert Attachment.query.count()==2
    assert c.get(f"/api/v3/ai/plans/{p['id']}",headers=HEADERS).json["status"]=="applied"


def test_receipt_download_and_undo_refuse_reused_attachment_id(tmp_path,monkeypatch):
    app,c,a,p,r=applied_files(tmp_path,monkeypatch)
    aid=r["result"][0]["attachment_id"]
    assert c.delete(f"/api/attachments/{aid}",headers=HEADERS).status_code==200
    other=c.post(f"/api/notes/{a['id']}/attachments",data={"file":(BytesIO(b"unrelated"),"report.txt")},headers=HEADERS).json
    assert other["id"]==aid  # SQLite reuses the highest deleted ID.
    assert c.get(f"/api/v3/ai/plans/{p['id']}/files/0",headers=HEADERS).status_code==409
    assert undo_file(c,p).status_code==409
    assert c.get(f"/attachments/{aid}",headers=HEADERS).data==b"unrelated"


def test_cleanup_retry_and_unchanged_original(tmp_path,monkeypatch):
    app,c,a,p,r=applied_files(tmp_path,monkeypatch)
    path=Path(app.config["UPLOAD_FOLDER"])/f"script-{p['id']}-0.txt"
    unlink=Path.unlink
    def fail(self,*args,**kwargs):
        if self==path:raise PermissionError("synthetic cleanup failure")
        return unlink(self,*args,**kwargs)
    with monkeypatch.context() as patch:
        patch.setattr(Path,"unlink",fail)
        result=undo_file(c,p)
    assert result.status_code==200,result.json
    assert result.json["status"]=="undone" and result.json["cleanup_pending"]
    assert path.exists()
    with app.app_context():assert Attachment.query.count()==0
    assert c.get(f"/api/v3/ai/plans/{p['id']}",headers=HEADERS).json["cleanup_pending"]
    assert c.get(f"/api/v3/ai/plans/{p['id']}/files/0",headers=HEADERS).status_code==404
    # Even after detachment, changed bytes must not be removed by a retry.
    path.write_bytes(b"changed")
    assert undo_file(c,p).json["cleanup_pending"] and path.read_bytes()==b"changed"
    path.write_bytes(b"Generated report")
    assert not undo_file(c,p).json["cleanup_pending"]
    assert not path.exists()


@pytest.mark.parametrize("committed",[False,True])
def test_undo_uncertain_commit_never_unlinks_before_confirmation(tmp_path,monkeypatch,committed):
    from sqlalchemy.exc import SQLAlchemyError
    app,c,a,p,r=applied_files(tmp_path,monkeypatch)
    path=Path(app.config["UPLOAD_FOLDER"])/f"script-{p['id']}-0.txt"
    real=db.session.commit
    def fail():
        if committed:real()
        raise SQLAlchemyError("synthetic uncertain undo commit")
    with monkeypatch.context() as patch:
        patch.setattr(db.session,"commit",fail)
        assert undo_file(c,p).status_code==500
    assert path.read_bytes()==b"Generated report"
    with app.app_context():assert Attachment.query.count()==(0 if committed else 1)
    result=undo_file(c,p)
    assert result.status_code==200,result.json
    assert result.json["status"]=="undone" and not result.json["cleanup_pending"]
    assert not path.exists()

def test_cleanup_directory_sync_failure_is_retryable(tmp_path,monkeypatch):
    app,c,a,p,r=applied_files(tmp_path,monkeypatch)
    path=Path(app.config["UPLOAD_FOLDER"])/f"script-{p['id']}-0.txt"
    with monkeypatch.context() as patch:
        def fail(_fd):
            raise OSError("synthetic directory sync failure")
        patch.setattr(files.os,"fsync",fail)
        result=undo_file(c,p)
    assert result.status_code==200,result.json
    assert result.json["status"]=="undone" and result.json["cleanup_pending"]
    assert not path.exists()
    assert c.get(f"/api/v3/ai/plans/{p['id']}",headers=HEADERS).json["cleanup_pending"]
    assert not undo_file(c,p).json["cleanup_pending"]


def output_attach(index,name="new.txt",data=b"New file"):
    op=operation(name=name,data=data)
    del op["note_id"]
    return op | {"output_index":index}


def mixed_preview(tmp_path,monkeypatch):
    app,c=enabled(tmp_path);a=note(c,headers=HEADERS)
    dest=target(c,headers=HEADERS)
    ops=[{"action":"create","title":"Created","content":"New body"},
         output_attach(0),
         {"action":"update","note_id":a["id"],"title":"Updated","content":"Changed","move":True},
         operation(a["id"],"existing.txt")]
    simulate(monkeypatch,ops)
    response=request(c,"# fixed fixture", [a["id"]], dest)
    assert response.status_code==201,response.json
    return app,c,a,dest,response.json


def test_combined_apply_backup_undo(tmp_path,monkeypatch):
    from notes_app.models import Note, NoteRevision
    from notes_app.migrate_postgres import read_snapshot
    app,c,a,dest,p=mixed_preview(tmp_path,monkeypatch)
    with app.app_context():
        assert Note.query.count()==1 and Attachment.query.count()==0
    assert not list((tmp_path/"uploads").iterdir())
    read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    r=apply(c,p,headers=HEADERS)
    assert r.status_code==200,r.json
    assert r.json["can_undo"]
    result=r.json["result"]
    nid=result[0]["note_id"]
    assert [i["action"] for i in result]==["create","attach","update","attach"]
    assert result[1]["note_id"]==nid and result[3]["note_id"]==a["id"]
    new=c.get(f"/api/notes/{nid}",headers=HEADERS).json
    assert new["title"]=="Created" and new["section_id"]==dest["section_id"]
    old=c.get(f"/api/notes/{a['id']}",headers=HEADERS).json
    assert old["content"]=="Changed" and old["section_id"]==dest["section_id"]
    endpoint=f"/api/v3/ai/plans/{p['id']}/files/"
    assert c.get(endpoint+"0",headers=HEADERS).status_code==404
    assert c.get(endpoint+"1",headers=HEADERS).data==b"New file"
    assert c.get(endpoint+"3",headers=HEADERS).data==b"Generated report"
    assert apply(c,p,headers=HEADERS).json==r.json
    read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    undone=undo_file(c,p)
    assert undone.status_code==200,undone.json
    assert undone.json["status"]=="undone" and not undone.json["cleanup_pending"]
    assert undo_file(c,p).json==undone.json
    with app.app_context():
        assert db.session.get(Note,nid).deleted_at is not None
        assert db.session.get(Note,a["id"]).content=="Original"
        assert db.session.get(Note,a["id"]).title=="Before"
        assert db.session.get(Note,a["id"]).section_id==a["section_id"]
        assert Attachment.query.count()==0 and NoteRevision.query.count()>=3
    assert not list((tmp_path/"uploads").iterdir())
    read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")


def test_combined_failure_rolls_back_and_later_edit_blocks_undo(tmp_path,monkeypatch):
    from notes_app.models import Note, NoteRevision
    app,c,a,dest,p=mixed_preview(tmp_path,monkeypatch)
    with app.app_context():initial=NoteRevision.query.count()
    real=files.write_file
    def fail(path,data):
        if path.name.endswith("-3.txt"):raise OSError("fixture")
        return real(path,data)
    with monkeypatch.context() as patch:
        patch.setattr(files,"write_file",fail)
        assert apply(c,p,headers=HEADERS).status_code==500
    with app.app_context():
        assert Note.query.count()==1 and Attachment.query.count()==0
        assert NoteRevision.query.count()==initial
        assert db.session.get(Note,a["id"]).content=="Original"
    assert not list((tmp_path/"uploads").iterdir())
    result=apply(c,p,headers=HEADERS)
    assert result.status_code==200,result.json
    c.patch(f"/api/notes/{a['id']}",json={"content":"Later edit"},headers=HEADERS)
    assert undo_file(c,p).status_code==409
    with app.app_context():
        assert Attachment.query.count()==2
        assert db.session.get(Note,result.json["result"][0]["note_id"]).deleted_at is None


@pytest.mark.parametrize("index",[-1,1,2,True,"0"])
def test_combined_invalid_output_reference(index):
    snapshot={"sources":{},"destination":{"notebook_id":1}}
    with pytest.raises(OperationError):
        files.normalize_batch([{"action":"create","title":"New","content":"Body"},output_attach(index)],snapshot)


def test_combined_payload_fixture(monkeypatch,capsys):
    monkeypatch.setattr(isolated_payload,"verify_runtime",lambda:None)
    monkeypatch.setattr(sys,"stdin",StringIO(json.dumps({"script":"out=create('New','Body')\nattach(out,'new.txt','New file')","documents":[]})))
    assert isolated_payload.main()==0
    assert json.loads(capsys.readouterr().out)=={"operations":[{"action":"create","title":"New","content":"Body"},output_attach(0)]}


def test_combined_merge_split_file_targets_preserve_sources(tmp_path,monkeypatch):
    app,c=enabled(tmp_path)
    a=note(c,"First","Original one",headers=HEADERS)
    b=note(c,"Second","Original two",headers=HEADERS)
    dest=target(c,headers=HEADERS)
    ops=[{"action":"merge","source_ids":[a["id"],b["id"]],"title":"Combined","content":"Combined body"},
         output_attach(0,"merged.txt"),
         {"action":"split","source_ids":[a["id"]],"title":"Part one","content":"One"},
         {"action":"split","source_ids":[a["id"]],"title":"Part two","content":"Two"},
         output_attach(3,"split.txt")]
    simulate(monkeypatch,ops)
    response=request(c,"# fixed fixture",[a["id"],b["id"]],dest)
    assert response.status_code==201,response.json
    result=apply(c,response.json,headers=HEADERS)
    assert result.status_code==200,result.json
    rows=result.json["result"]
    assert rows[0]["note_id"]==rows[1]["note_id"]
    assert rows[3]["note_id"]==rows[4]["note_id"]
    assert rows[2]["note_id"]!=rows[4]["note_id"]
    assert undo_file(c,response.json).status_code==200
    for source in (a,b):
        assert c.get(f"/api/notes/{source['id']}",headers=HEADERS).json["content"]==source["content"]


def test_combined_stale_source_prevents_all_writes(tmp_path,monkeypatch):
    from notes_app.models import Note
    app,c,a,dest,p=mixed_preview(tmp_path,monkeypatch)
    c.patch(f"/api/notes/{a['id']}",json={"content":"Changed before approval"},headers=HEADERS)
    assert apply(c,p,headers=HEADERS).status_code==409
    with app.app_context():
        assert Note.query.count()==1 and Attachment.query.count()==0
    assert not list((tmp_path/"uploads").iterdir())
