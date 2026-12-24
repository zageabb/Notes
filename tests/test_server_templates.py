import json
from io import BytesIO
from zipfile import ZipFile

from notes_app import create_app
from notes_app.models import db, ExportTemplateLibrary
from test_template_profiles import sample_library, png_logo


def test_server_template_ownership_revision_restart_and_backup(tmp_path):
    config={"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'notes.db'}",
            "UPLOAD_FOLDER":str(tmp_path/'uploads'),"NOTES_AUTH_MODE":"uda-owner",
            "NOTES_UDA_OWNER":"owner@example.test","NOTES_UDA_ASSERTION":"a"*32,
            "NOTES_PUBLIC_ORIGIN":"https://notes.example.test"}
    headers={"X-Notes-Proxy-Assertion":"a"*32,"X-UDA-User":"owner@example.test","X-Notes-Request":"1"}
    path="/api/v3/export-templates"
    app=create_app(config)
    c=app.test_client()
    assert c.get(path).status_code==401
    assert c.get(path,headers=headers).status_code==403
    note=c.post("/api/notes",json={"title":"Original","content":"Saved document."},headers=headers).json
    assert c.post("/api/v3/workspace/bootstrap",json={"confirm":True},headers=headers).status_code==201
    original=c.get(f"/api/notes/{note['id']}",headers=headers).json
    empty=c.get(path,headers=headers)
    assert empty.json=={"revision":None,"library":{"version":5,"profiles":[],"defaultName":None}}
    assert empty.headers["Cache-Control"]=="no-store"
    library=sample_library()
    library["profiles"][0]["settings"]["logo"]=png_logo()
    payload={"expected_revision":None,"library":library}
    assert c.put(path,json=payload,headers={k:v for k,v in headers.items() if k!="X-Notes-Request"}).status_code==403
    saved=c.put(path,json=payload,headers=headers)
    assert saved.status_code==200 and saved.json["library"]==library
    revision=saved.json["revision"]
    assert c.put(path,json=payload,headers=headers).status_code==409
    assert c.get(path,headers={**headers,"X-UDA-User":"other@example.test"}).status_code==403
    assert c.get(f"/api/notes/{note['id']}",headers=headers).json==original
    c=create_app(config).test_client()
    assert c.get(path,headers=headers).json==saved.json
    backup=c.get("/export/backup.zip",headers=headers)
    assert backup.status_code==200
    with ZipFile(BytesIO(backup.data)) as archive:
        assert json.loads(archive.read("notes.json"))["export_templates"]==library
    bad=sample_library()
    bad["profiles"][0]["settings"]["logo"]={"base64":"PHN2Zy8+","mime":"image/svg+xml"}
    assert c.put(path,json={"expected_revision":revision,"library":bad},headers=headers).status_code==422
    assert c.get(path,headers=headers).json==saved.json
    cleared=c.put(path,json={"expected_revision":revision,"library":{"version":5,"profiles":[],"defaultName":None}},headers=headers)
    assert cleared.status_code==200 and cleared.json["revision"]!=revision
    assert c.put(path,json=payload,headers=headers).status_code==409
    with app.app_context():
        assert ExportTemplateLibrary.query.count()==1
        assert ExportTemplateLibrary.query.first().revision==cleared.json["revision"]


def test_legacy_server_templates_disabled(tmp_path):
    app=create_app({"TESTING":True,"SQLALCHEMY_DATABASE_URI":f"sqlite:///{tmp_path/'legacy.db'}",
        "UPLOAD_FOLDER":str(tmp_path/'uploads'),"NOTES_AUTH_MODE":"legacy"})
    c=app.test_client()
    assert c.get("/api/v3/export-templates").status_code==403
    assert c.put("/api/v3/export-templates",json={"expected_revision":None,"library":sample_library()}).status_code==403
    with app.app_context():
        assert ExportTemplateLibrary.query.count()==0
