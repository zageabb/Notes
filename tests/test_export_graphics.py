import base64
from io import BytesIO
from pathlib import Path

import fitz
from docx import Document
import pytest

from notes_app import create_app
from notes_app.document_export import export_document, Layout, ExportError, parse_layout
from notes_app.export_graphics import normalize_image

SOURCE = "## Example\n\n```mermaid\nflowchart LR\n A --> B\n```\n\n```math\nP=VI\n```\n\n"


def sample_png():
    p = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 80, 50), False)
    p.clear_with(100)
    return p.tobytes("png")


def fixture_client(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path/'test.db'}",
                      "UPLOAD_FOLDER": str(tmp_path/"uploads")})
    return app.test_client()


def test_graphics_and_layout_formats():
    data = sample_png()
    encoded = base64.b64encode(data).decode()
    source = SOURCE + "![Embedded](attachments/1)\n\n![Not external](https://example.invalid/secret.png)"
    layout = Layout("letter", "landscape", 25, True, True)
    args = {"layout": layout, "assets": {"0": encoded, "1": encoded}, "load_attachment": lambda n: data if n == 1 else None}
    html = export_document("Fixture", source, "html", **args).decode()
    assert html.count("data:image/png;base64,") == 3 and "size:letter landscape" in html
    assert "secret.png" not in html and "[Image: Not external]" in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx", **args)))
    assert len(doc.inline_shapes) == 3 and doc.sections[0].page_width > doc.sections[0].page_height
    assert doc.sections[0].header.paragraphs[0].text == "Fixture"
    assert "PAGE" in doc.sections[0].footer._element.xml
    with fitz.open(stream=export_document("Fixture", source, "pdf", **args), filetype="pdf") as pdf:
        assert sum(len(p.get_image_info()) for p in pdf) == 3
        assert pdf[0].rect.width > pdf[0].rect.height and "Page 1 of" in pdf[0].get_text()
    fallback = export_document("Fixture", source, "html", assets={}).decode()
    assert "mermaid source" in fallback and "math source" in fallback and "[Image: Embedded]" in fallback


def test_scoped_attachment_and_exact_revision(tmp_path):
    c=fixture_client(tmp_path)
    def create(title):
        return c.post("/api/notes", json={"title":title,"content":SOURCE}).json["id"]
    note, other = create("Fixture"),create("Other")
    a = c.post(f"/api/notes/{note}/attachments", data={"file":(BytesIO(sample_png()),"own.png")}).json["id"]
    b = c.post(f"/api/notes/{other}/attachments", data={"file":(BytesIO(sample_png()),"other.png")}).json["id"]
    content=SOURCE+f"![Own](attachments/{a})\n\n![Other](attachments/{b})\n\n![External](https://example.invalid/attachments/{a})"
    assert c.patch(f"/api/notes/{note}", json={"content":content}).status_code == 200
    m=c.get(f"/api/v3/export/{note}/manifest").json
    assert [(x["id"],x["kind"]) for x in m["blocks"]] == [("0","mermaid"),("1","math")]
    req={"revision":m["revision"], "layout":{}, "assets":{}}
    assert c.post(f"/api/v3/export/{other}/html", json=req).status_code == 409
    response=c.post(f"/api/v3/export/{note}/html",json=req)
    assert response.status_code == 200 and response.text.count("data:image/png;base64,")==1
    assert "[Image: Other]" in response.text and "[Image: External]" in response.text
    assert c.get(f"/api/notes/{note}").json["content"] == content
    assert c.patch(f"/api/notes/{note}",json={"content":"Changed"}).status_code==200
    assert c.post(f"/api/v3/export/{note}/html",json=req).status_code==409


def test_export_rejects_untrusted_or_oversized_graphics(tmp_path):
    c=fixture_client(tmp_path)
    note=c.post("/api/notes",json={"title":"Fixture","content":SOURCE}).json["id"]
    revision=c.get(f"/api/v3/export/{note}/manifest").json["revision"]
    for assets in ({"0":"not base64!"},{"0":base64.b64encode(b"<svg/>").decode()},{"99":base64.b64encode(sample_png()).decode()}):
        response=c.post(f"/api/v3/export/{note}/pdf",json={"revision":revision,"layout":{},"assets":assets})
        assert response.status_code==422
    with pytest.raises(ExportError):
        normalize_image(b"<svg/>",png_only=True)
    big=bytearray(sample_png());big[16:20]=(100000).to_bytes(4,"big")
    with pytest.raises(ExportError):
        normalize_image(bytes(big))
    for invalid in ({"paper":"bad"},{"margin_mm":True},{"running_header":"yes"},{"orientation":[]},{"extra":1}):
        with pytest.raises(ExportError):
            parse_layout(invalid)



def test_inline_manifest_export_and_revision(tmp_path):
    c = fixture_client(tmp_path)
    source = r"Power \(P=VI\), resistance \(R=V/I\). Literal `\(not_math\)`." + "\n\n" + SOURCE
    note = c.post("/api/notes", json={"title": "Fixture", "content": source}).json["id"]
    m = c.get(f"/api/v3/export/{note}/manifest").json
    assert [(b["id"], b["kind"]) for b in m["blocks"]] == [
        ("0", "mermaid"), ("1", "math"), ("2", "inline-math"), ("3", "inline-math")
    ]
    assert [b["source"] for b in m["blocks"][2:]] == ["P=VI", "R=V/I"]
    req = {"revision": m["revision"], "layout": {}, "assets": {"2": base64.b64encode(sample_png()).decode()}}
    enhanced = c.post(f"/api/v3/export/{note}/html", json=req)
    assert enhanced.status_code == 200
    assert enhanced.text.count("data:image/png;base64,") == 1
    assert r'alt="\(P=VI\)"' in enhanced.text
    assert r"\(R=V/I\)" in enhanced.text and r"\(not_math\)" in enhanced.text
    quick = c.get(f"/export/note/{note}.html")
    assert quick.status_code == 200
    assert r"\(P=VI\)" in quick.text and "data:image/png;base64," not in quick.text
    assert c.get(f"/api/notes/{note}").json["content"] == source
    assert c.patch(f"/api/notes/{note}", json={"content": source + "\nchanged"}).status_code == 200
    assert c.post(f"/api/v3/export/{note}/html", json=req).status_code == 409


def test_export_profile_request_is_read_only_and_validated(tmp_path):
    c = fixture_client(tmp_path)
    note = c.post("/api/notes", json={"title":"Fixture","content":"# Heading\n\nBody."}).json
    revision = c.get(f"/api/v3/export/{note['id']}/manifest").json["revision"]
    req = {"revision":revision, "layout":{"profile":"corporate","cover":True,
            "brand":"ACME <Engineering>","footer":"Internal","accent":"234567","table_tint":"EFEFEF",
            "font":"serif","body_size":12,"cover_alignment":"center"},"assets":{}}
    response = c.post(f"/api/v3/export/{note['id']}/html", json=req)
    assert response.status_code == 200
    assert 'ACME &lt;Engineering&gt;' in response.text
    assert 'class="notes-export-cover"' in response.text
    assert 'class="notes-export-footer">Internal' in response.text
    assert '#234567' in response.text and 'font-size:12pt;font-family:serif' in response.text
    assert c.get(f"/api/notes/{note['id']}").json == note
    for invalid in ({"profile":"../../custom.docx"}, {"cover":"true"}, {"footer":"bad\ntext"}, {"accent":"FFFFFF"}, {"font":"url(remote)"}, {"body_size":100}):
        req["layout"] = invalid
        assert c.post(f"/api/v3/export/{note['id']}/html", json=req).status_code == 422


def test_print_preview_uses_scoped_revision_and_returns_png(tmp_path):
    c = fixture_client(tmp_path)
    note = c.post("/api/notes", json={"title":"Print fixture","content":"# Heading\n\nSaved body."}).json
    other = c.post("/api/notes", json={"title":"Other","content":"Other body."}).json
    rev = c.get(f"/api/v3/export/{note['id']}/manifest").json["revision"]
    req = {"revision":rev,"assets":{},"layout":{"cover":True,"accent":"234567"},"page":1}
    path = f"/api/v3/export/{note['id']}/preview"
    first = c.post(path,json=req)
    assert first.status_code == 200 and first.mimetype == "image/png"
    assert first.data.startswith(b"\x89PNG\r\n\x1a\n")
    assert first.headers["X-Notes-Page-Count"] == "2"
    assert first.headers["X-Notes-Page-Number"] == "1"
    assert "no-store" in first.headers["Cache-Control"]
    assert first.headers["X-Content-Type-Options"] == "nosniff"
    second = c.post(path,json={**req,"page":2})
    assert second.status_code == 200 and second.data != first.data
    assert second.headers["X-Notes-Page-Number"] == "2"
    assert c.post(path,json={**req,"page":3}).status_code == 422
    assert c.post(path,json={**req,"page":True}).status_code == 422
    assert c.post(path,json={**req,"page":201}).status_code == 422
    assert c.post(f"/api/v3/export/{other['id']}/preview",json=req).status_code == 409
    assert c.post("/api/v3/export/999999/preview",json=req).status_code == 404
    assert c.get(f"/api/notes/{note['id']}").json == note
    assert c.patch(f"/api/notes/{note['id']}",json={"content":"Changed"}).status_code == 200
    assert c.post(path,json=req).status_code == 409


def test_logo_export_preview_and_revision_guard(tmp_path):
    c = fixture_client(tmp_path)
    note = c.post("/api/notes", json={"title":"Fixture","content":"---\nsubject: Inspection\n---\n\nBody."}).json
    path = f"/api/v3/export/{note['id']}"
    rev = c.get(path+"/manifest").json["revision"]
    req = {"revision":rev,"assets":{},"layout":{"cover":True,"cover_details":True},
           "logo":base64.b64encode(sample_png()).decode()}
    response = c.post(path+"/html",json=req)
    assert response.status_code == 200 and 'alt="Corporate logo"' in response.text
    assert "Subject: Inspection" in response.text
    preview = c.post(path+"/preview",json={**req,"page":1})
    assert preview.status_code == 200 and preview.headers["X-Notes-Page-Count"] == "2"
    assert c.post(path+"/html",json={**req,"logo":"https://example.invalid/logo.png"}).status_code == 422
    assert c.post(path+"/html",json={**req,"logo":None}).status_code == 400
    assert c.get(f"/api/notes/{note['id']}").json == note
    assert c.patch(f"/api/notes/{note['id']}",json={"content":"Changed"}).status_code == 200
    assert c.post(path+"/html",json=req).status_code == 409

def test_cover_styles_scoped_export_and_preview(tmp_path):
    c = fixture_client(tmp_path)
    note = c.post("/api/notes",json={"title":"Report","content":"Saved body."}).json
    path = f"/api/v3/export/{note['id']}"
    rev = c.get(path+"/manifest").json["revision"]
    req = {"revision":rev,"assets":{},"layout":{"cover":True,"cover_style":"report","cover_subtitle":"Technical specification"}}
    response = c.post(path+"/html",json=req)
    assert response.status_code == 200 and "Technical specification" in response.text
    assert ".notes-export-cover h1{font-size:30pt}" in response.text
    response = c.post(path+"/preview",json={**req,"page":1})
    assert response.status_code == 200 and response.headers["X-Notes-Page-Count"] == "2"
    for invalid in [{"cover_style":"custom"},{"cover_subtitle":"x"*61}]:
        assert c.post(path+"/html",json={**req,"layout":invalid}).status_code == 422
    assert c.get(f"/api/notes/{note['id']}").json == note

def test_running_header_reference_and_logo_preview_api(tmp_path):
    c = fixture_client(tmp_path)
    note = c.post("/api/notes",json={"title":"Report","content":"---\nreference: ENG-001\nversion: 2.0\nstatus: Draft\n---\n\nSaved body."}).json
    path = f"/api/v3/export/{note['id']}"
    rev = c.get(path+"/manifest").json["revision"]
    req = {"revision":rev,"assets":{},"layout":{"cover":True,"header_logo":True,"header_details":True,
        "header_alignment":"right","footer_alignment":"center","footer":"Internal","page_numbers":True,"hide_cover_chrome":True},
        "logo":base64.b64encode(sample_png()).decode()}
    pdf = c.post(path+"/pdf",json=req)
    assert pdf.status_code == 200
    with fitz.open(stream=pdf.data,filetype="pdf") as doc:
        assert "Internal" not in doc[0].get_text()
        assert "Ref: ENG-001 | Rev: 2.0 | Status: Draft" in doc[1].get_text()
        assert len(doc[1].get_image_info()) == 1
    preview = c.post(path+"/preview",json={**req,"page":2})
    assert preview.status_code == 200 and preview.headers["X-Notes-Page-Number"] == "2"
    assert c.post(path+"/pdf",json={**req,"layout":{"header_logo":"true"}}).status_code == 422
    assert c.get(f"/api/notes/{note['id']}").json == note
