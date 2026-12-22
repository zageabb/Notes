from io import BytesIO
import json
import zipfile

from notes_app import create_app
from notes_app.models import db, SteReference
from notes_app.migrate_postgres import read_snapshot
from notes_app.ste import check_text, validate_pack
from test_dictionary import fixture, add
from test_workspaces import config, HEADERS, URL as BOOTSTRAP

URL="/api/v3/ste"


def entry(word,status="allowed",**kw):
    return {"word":word,"status":status,"part_of_speech":"noun","meaning":"Synthetic fixture","forms":[],"alternatives":[],**kw}


def pack():
    return {"format":"notes-ste-reference-v1","issue":"Synthetic issue only","source":"Test fixture, not ASD-STE100",
            "entries":[entry("widget",forms=["widgets"]),entry("badword","not_allowed",alternatives=["widget"]),
                       entry("mixed"),entry("mixed","not_allowed",part_of_speech="verb"),entry("test phrase")]}


def upload(c,version=0,authorized=True,data=None,headers=None):
    return c.post(URL+"/reference",json={"pack":data or pack(),"expected_version":version,"authorized":authorized},headers=headers or {})


def check(c,n,content,headers=None):
    return c.post(URL+"/check",json={"note_id":n,"content":content},headers=headers or {})


def test_import_and_lexical_evidence(tmp_path):
    c=fixture(tmp_path).test_client()
    n=c.post("/api/notes",json={"title":"Test","content":"Unchanged"}).json["id"]
    other=c.post("/api/notes",json={"title":"Other"}).json["id"]
    add(c,term="CT");add(c,n,term="Draft",approved=False);add(c,other,term="Hidden")
    add(c,term="badword");add(c,term="badword widget")
    empty=check(c,n,"CT unknown").json
    assert empty["counts"]=={"custom_approved":1,"reference_missing":1}
    assert upload(c,authorized=False).status_code==400
    r=upload(c);assert r.status_code==200 and not r.json["reference"]["verified"]
    assert upload(c).status_code==409
    invalid=pack();invalid["entries"].append(invalid["entries"][0])
    assert upload(c,1,data=invalid).status_code==400
    assert c.get(URL).json["reference"]==r.json["reference"]
    source="😀 widgets badword widget mixed CT Draft Hidden unknown 123 test phrase"
    report=check(c,n,source).json
    assert report["counts"]=={"listed_allowed":4,"listed_not_allowed":1,"review":1,"custom_approved":1,"custom_draft":1,"not_in_reference":2,"number_or_identifier":1}
    assert report["rows"][0]["start"]==3
    assert report["rows"][1]["reference_matches"][0]["alternatives"]==["widget"]
    assert not report["compliance_verified"]
    assert check(c,99999,"word").status_code==404
    assert check(c,n,"a"*100001).status_code==413
    assert c.get(f"/api/notes/{n}").json["content"]=="Unchanged"
    assert upload(c,1).json["reference"]["version"]==2


def test_markdown_exclusions_offsets():
    text="""---
title: secret
---
# Widget
| Widget | badword |
```mermaid
hidden graph
```
~~~python
hidden code
~~~
    indented code
See [widget](https://example.org/url) and `private` <!-- hidden comment -->.
😀 widgets
"""
    r=check_text(text,pack()["entries"])
    assert [x["text"] for x in r["rows"]]==["Widget","Widget","badword","See","widget","and","widgets"]
    assert r["rows"][-1]["line"]==14
    for row in r["rows"]:
        assert text.encode("utf-16-le")[2*row["start"]:2*row["end"]].decode("utf-16-le")==row["text"]
    assert r["excluded"]["fenced_lines"]==6


def test_reference_adoption_backup_and_migration(tmp_path):
    old=fixture(tmp_path)
    c=old.test_client()
    with old.app_context():
        db.session.execute(db.text("DROP TABLE notes_ste_reference"));db.session.commit()
    c=fixture(tmp_path).test_client()
    assert upload(c).status_code==200
    owner=create_app(config(tmp_path)).test_client()
    assert owner.get(URL).status_code==401
    assert owner.post(BOOTSTRAP,json={"confirm":True},headers=HEADERS).status_code==201
    assert owner.get(URL,headers=HEADERS).json["reference"]["entry_count"]==5
    assert owner.get(URL,headers={**HEADERS,"X-UDA-User":"other@example.invalid"}).status_code==403
    with zipfile.ZipFile(BytesIO(owner.get("/export/backup.zip",headers=HEADERS).data)) as z:
        assert json.loads(z.read("notes.json"))["ste_reference"]["entries"]==pack()["entries"]
    rows,_=read_snapshot(tmp_path/"notes.db",tmp_path/"uploads")
    assert rows["notes_ste_reference"][0]["workspace_id"]==rows["notes_workspace"][0]["id"]
    assert rows["notes_ste_reference"][0]["digest"]==validate_pack(pack())["digest"]


def test_ai_opt_in_and_no_mutation(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client()
    n=c.post("/api/notes",json={"title":"Test","content":"badword widget"}).json["id"]
    assert upload(c).status_code==200
    calls=[]
    def model(prompt,**kw):
        calls.append(prompt);return "widget"
    monkeypatch.setattr("notes_app.routes.ollama_generate",model)
    monkeypatch.setattr("notes_app.services.ollama_generate",model)
    data={"note_id":n,"message":"Review"}
    assert "ste_evidence" not in c.post("/api/ai/chat",json=data).json
    assert "VOCABULARY FINDINGS" not in calls[-1]
    r=c.post("/api/ai/chat",json={**data,"include_ste":True})
    assert r.json["ste_evidence"]["counts"]["listed_not_allowed"]==1
    assert "VOCABULARY FINDINGS" in calls[-1]
    c.post("/api/ai/chat",json={**data,"scope":"knowledge","include_ste":True})
    assert "VOCABULARY FINDINGS" not in calls[-1]
    r=c.post("/api/ai/skill",json={"note_id":n,"skill":"rewrite","include_ste":True})
    assert r.json["kind"]=="content" and "ste_evidence" in r.json
    assert c.get(f"/api/notes/{n}").json["content"]=="badword widget"
