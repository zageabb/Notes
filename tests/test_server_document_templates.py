import json
from io import BytesIO
from zipfile import ZipFile

from notes_app import create_app
from notes_app.models import db, DocumentTemplateLibrary, ExportTemplateLibrary
from notes_app.document_templates import empty_library
from test_document_templates import library


def test_private_document_templates_owner_revision_restart_backup(tmp_path):
    config={"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}",
            "UPLOAD_FOLDER":str(tmp_path/'uploads'),"NOTES_AUTH_MODE":"uda-owner",
            "NOTES_UDA_OWNER":"owner@example.test","NOTES_UDA_ASSERTION":"a"*32,
            "NOTES_PUBLIC_ORIGIN":"https://notes.example.test"}
    headers={"X-Notes-Proxy-Assertion":"a"*32,"X-UDA-User":"owner@example.test","X-Notes-Request":"1"}
    path="/api/v3/document-templates"
    app=create_app(config)
    c=app.test_client()
    assert c.get(path).status_code==401
    assert c.get(path,headers=headers).status_code==403
    note=c.post("/api/notes",json={"title":"Original","content":"Saved document."},headers=headers).json
    assert c.post("/api/v3/workspace/bootstrap",json={"confirm":True},headers=headers).status_code==201
    original=c.get(f"/api/notes/{note['id']}",headers=headers).json
    empty=c.get(path,headers=headers)
    assert empty.json=={"revision":None,"library":empty_library()}
    assert empty.headers["Cache-Control"]=="no-store"
    content=library("Private report","---\ntitle: {{title}}\n---\n\n# Findings")
    payload={"expected_revision":None,"library":content}
    assert c.put(path,json=payload,headers={k:v for k,v in headers.items() if k!="X-Notes-Request"}).status_code==403
    saved=c.put(path,json=payload,headers=headers)
    assert saved.status_code==200 and saved.json["library"]==content
    revision=saved.json["revision"]
    assert c.put(path,json=payload,headers=headers).status_code==409
    assert c.get(path,headers={**headers,"X-UDA-User":"other@example.test"}).status_code==403
    assert c.get(f"/api/notes/{note['id']}",headers=headers).json==original
    c=create_app(config).test_client()
    assert c.get(path,headers=headers).json==saved.json
    assert c.get("/api/v3/export-templates",headers=headers).json["library"]["profiles"]==[]
    backup=c.get("/export/backup.zip",headers=headers)
    assert backup.status_code==200
    with ZipFile(BytesIO(backup.data)) as archive:
        payload_backup=json.loads(archive.read("notes.json"))
        assert payload_backup["document_templates"]==content
        assert payload_backup["export_templates"] is None
    assert c.put(path,json={"expected_revision":revision,"library":library("WORK PROCEDURE")},headers=headers).status_code==422
    assert c.get(path,headers=headers).json==saved.json
    updated=c.put(path,json={"expected_revision":revision,"library":library("Renamed","New body")},headers=headers)
    assert updated.status_code==200 and updated.json["revision"]!=revision
    cleared=c.put(path,json={"expected_revision":updated.json["revision"],"library":empty_library()},headers=headers)
    assert cleared.status_code==200 and cleared.json["revision"]!=updated.json["revision"]
    assert c.put(path,json=payload,headers=headers).status_code==409
    with app.app_context():
        assert DocumentTemplateLibrary.query.count()==1
        assert ExportTemplateLibrary.query.count()==0


def test_legacy_document_templates_disabled(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'legacy.db'}",
        "UPLOAD_FOLDER":str(tmp_path/'uploads'),"NOTES_AUTH_MODE":"legacy"})
    c=app.test_client()
    assert c.get("/api/v3/document-templates").status_code==403
    assert c.put("/api/v3/document-templates",json={"expected_revision":None,"library":library()}).status_code==403
    with app.app_context():
        assert DocumentTemplateLibrary.query.count()==0


def test_additive_document_template_table_on_existing_sqlite_library(tmp_path):
    config={"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'legacy.db'}",
            "UPLOAD_FOLDER":str(tmp_path/'uploads'),"NOTES_AUTH_MODE":"legacy"}
    app=create_app(config)
    c=app.test_client()
    note=c.post("/api/notes",json={"title":"Before upgrade","content":"Preserve me"}).json
    with app.app_context():
        DocumentTemplateLibrary.__table__.drop(db.engine)
    upgraded=create_app(config)
    c=upgraded.test_client()
    assert c.get(f"/api/notes/{note['id']}").json["content"]=="Preserve me"
    with upgraded.app_context():
        assert DocumentTemplateLibrary.query.count()==0
