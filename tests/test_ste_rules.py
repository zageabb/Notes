from notes_app.ste import check_text
from notes_app.ste_rules import rule_report
from test_dictionary import fixture
from test_ste import entry, pack, upload

URL="/api/v3/ste/check"


def report(text,profile="procedural",entries=None):
    return rule_report(text,check_text(text,entries),profile)


def test_profiles_boundaries_and_offsets():
    text="😀 "+" ".join(["Inspect"]*21)+"."
    r=report(text)
    assert r["counts"]=={"5.1":1}
    row=r["findings"][0]
    assert row["start"]==3 and row["line"]==1 and row["column"]==3
    assert text.encode("utf-16-le")[2*row["start"]:2*row["end"]].decode("utf-16-le")==row["text"]
    assert "6.3" not in report(text,"descriptive")["counts"]
    assert report(" ".join(["word"]*26)+".","descriptive")["counts"]["6.3"]==1
    paragraphs=" ".join(["The unit works."]*7)
    assert report(paragraphs,"descriptive")["counts"]["6.6"]==1
    assert "6.6" not in report(paragraphs+"\n\nThe unit works.","procedural")["counts"]


def test_prose_and_markdown_boundaries():
    text="# "+"word "*30+"\n\n| A | B |\n| --- | --- |\n| "+"word "*30+"| B |\n\n```python\n"+"word "*50+"\n```\n\n- Inspect the unit.\n- Connect the cable.\n\nPressure is 2.5 bar. See Fig. 2. The unit works."
    r=report(text,"descriptive")
    assert not r["counts"]
    assert r["metrics"]["sentences"]==5
    assert r["skipped"]=={"headings":1,"table_lines":3}
    assert r["metrics"]["paragraphs"]==1


def test_contextual_review_is_not_certification():
    entries=[entry("unit"),entry("connect",part_of_speech="verb"),
             entry("open",part_of_speech="verb"),entry("open",part_of_speech="adjective",meaning="Not closed")]
    r=report("Unit is installed and connect the cable. Open the unit.","procedural",entries)
    assert r["counts"]=={"5.3":1,"passive_candidate":1,"5.2":1,"sense_review":1}
    assert all(row["kind"]=="language_review" for row in r["findings"])
    assert r["compliance_verified"] is False


def test_api_backwards_compatible_and_scope(tmp_path):
    c=fixture(tmp_path).test_client()
    n=c.post("/api/notes",json={"title":"Test","content":"The unit works."}).json
    data={"note_id":n["id"],"content":" ".join(["word"]*26)+"."}
    assert "writing_rules" not in c.post(URL,json=data).json
    assert c.post(URL,json={**data,"profile":None}).status_code==400
    assert c.post(URL,json={**data,"profile":[]}).status_code==400
    assert c.post(URL,json={**data,"profile":"wrong"}).status_code==400
    assert c.post(URL,json={**data,"profile":"descriptive"}).json["writing_rules"]["counts"]=={"6.3":1}
    assert c.post(URL,json={**data,"profile":"descriptive","note_id":999999}).status_code==404
    assert c.get(f"/api/notes/{n['id']}").json["content"]=="The unit works."


def test_ste_rewrite_consent_snapshot_and_nonmutation(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client()
    source="badword 25.\n\n```python\nprint(25)\n```"
    n=c.post("/api/notes",json={"title":"Test","content":source}).json
    c.post("/api/notes",json={"title":"Other","content":"PRIVATE_OTHER_NOTE"})
    assert upload(c).status_code==200
    calls=[]
    def model(prompt,**kw):
        calls.append(prompt)
        return "widget 30."
    monkeypatch.setattr("notes_app.services.ollama_generate",model)
    data={"note_id":n["id"],"skill":"ste_rewrite","ste_mode":"procedural","expected_updated_at":n["updated_at"]}
    ep="/api/ai/skill"
    assert c.post(ep,json=data).status_code==400
    assert c.post(ep,json={**data,"ste_confirm":True,"expected_updated_at":"outdated"}).status_code==409
    assert c.post(ep,json={**data,"ste_confirm":True,"ste_mode":None}).status_code==400
    assert not calls
    r=c.post(ep,json={**data,"ste_confirm":True})
    assert r.status_code==200
    assert r.json["value"]=="widget 30."
    comparison=r.json["ste_comparison"]
    assert comparison["before"]["vocabulary"]["listed_not_allowed"]==1
    assert comparison["after"]["vocabulary"]["listed_allowed"]==1
    assert len(comparison["warnings"])==2 and comparison["compliance_verified"] is False
    assert "PRIVATE_OTHER_NOTE" not in calls[0] and source in calls[0]
    assert c.get(f"/api/notes/{n['id']}").json["content"]==source
    monkeypatch.setattr("notes_app.services.ollama_generate",lambda *a,**k:" ")
    assert c.post(ep,json={**data,"ste_confirm":True}).status_code==400


def test_rewrite_refuses_truncated_source(tmp_path,monkeypatch):
    c=fixture(tmp_path).test_client()
    n=c.post("/api/notes",json={"title":"Long","content":"word "*4000}).json
    def fail(*args,**kwargs):
        raise AssertionError("Must not send a partial document")
    monkeypatch.setattr("notes_app.services.ollama_generate",fail)
    r=c.post("/api/ai/skill",json={"note_id":n["id"],"skill":"ste_rewrite","ste_mode":"descriptive","ste_confirm":True,"expected_updated_at":n["updated_at"]})
    assert r.status_code==400
