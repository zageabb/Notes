from io import BytesIO
from docx import Document
import fitz
import pytest

from notes_app import create_app
from notes_app.document_export import export_document, ExportError

SOURCE = '''## Inspection

**Strong** and *emphasis* with `P=VI`.

| Part | Qty |
| --- | ---: |
| Relay | **2** |

1. Start
2. Finish

```python
print("ok")
```

```mermaid
A --> B
```

```math
P = V I
```

![External image](https://example.invalid/secret.png)

[Reference](https://example.invalid/reference)

<img src="file:///etc/passwd" alt="local file">
<script>alert(1)</script>
'''


def test_html_safe_offline():
    body = export_document('<Fixture>', SOURCE, "html").decode()
    assert "&lt;Fixture&gt;" in body and "<table>" in body
    assert '<td align="right"><strong>2</strong></td>' in body
    assert "mermaid source" in body and "A --&gt; B" in body
    assert "math source" in body and "P = V I" in body
    assert "[Image: External image]" in body and "secret.png" not in body
    assert "file:///etc/passwd" not in body and "<script" not in body
    assert 'href="https://example.invalid/reference"' in body
    assert "default-src 'none'" in body


def test_editable_word_tables_and_formatting():
    doc = Document(BytesIO(export_document("Fixture", SOURCE, "docx")))
    assert doc.tables[0].cell(1, 0).text == "Relay"
    p = doc.tables[0].cell(1, 1).paragraphs[0]
    assert p.text == "2" and p.runs[0].bold
    assert any(r.text == "Strong" and r.bold for p in doc.paragraphs for r in p.runs)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert "mermaid source\nA --> B" in text and 'print("ok")' in text
    assert "math source\nP = V I" in text and "[Image: External image]" in text
    assert "secret.png" not in text and "file:///etc/passwd" not in text


def test_pdf_pagination_and_source():
    body = export_document("Fixture", SOURCE + "\n\n" + "\n\n".join(f"Paragraph {i}" for i in range(150)), "pdf")
    with fitz.open(stream=body, filetype="pdf") as doc:
        assert len(doc) > 1
        text = "\n".join(p.get_text() for p in doc)
        for value in ("Fixture", "Relay", "mermaid source", "A --> B", "math source", "P = V I", "Paragraph 149", "[Image: External image]"):
            assert value in text
        assert "secret.png" not in text and "file:///etc/passwd" not in text


def test_exports_are_scoped_read_only_and_named(tmp_path):
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path/'test.db'}",
                      "UPLOAD_FOLDER": str(tmp_path/"uploads")})
    client = app.test_client()
    note = client.post("/api/notes", json={"title":"Fixture", "content":SOURCE}).json
    for fmt, mimetype in (("html", "text/html"), ("docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"), ("pdf", "application/pdf")):
        resp = client.get(f"/export/note/{note['id']}.{fmt}")
        assert resp.status_code == 200 and resp.mimetype == mimetype
        assert f"note-{note['id']}.{fmt}" in resp.headers["Content-Disposition"]
        assert "no-store" in resp.headers["Cache-Control"]
        assert client.get(f"/export/note/99999.{fmt}").status_code == 404
    assert client.get(f"/export/note/{note['id']}.md").mimetype == "text/markdown"
    assert client.get(f"/export/note/{note['id']}.exe").status_code == 404
    assert client.get(f"/api/notes/{note['id']}").json == note


def test_export_limits():
    with pytest.raises(ExportError, match="512 KiB"):
        export_document("Fixture", "a"*524289, "html")
    with pytest.raises(ExportError, match="control"):
        export_document("Fixture", "\x00", "docx")

def test_pdf_does_not_silently_clip_wide_table():
    content = "| A | B |\n|---|---|\n| " + "a"*1000 + " | END |"
    try:
        payload = export_document("Fixture", content, "pdf")
    except ExportError as exc:
        assert "retain all text" in str(exc) or "cannot fit" in str(exc)
    else:
        with fitz.open(stream=payload, filetype="pdf") as d:
            text = "".join(p.get_text() for p in d)
            assert text.count("a") >= 1000 and "END" in text



def test_inline_equation_exports_keep_literal_tex():
    source = r"Power \(P=VI\). Resistance \(R=V/I\)."
    html = export_document("Fixture", source, "html").decode()
    assert r"\(P=VI\)" in html and r"\(R=V/I\)" in html
    assert "katex" not in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    text = "\n".join(p.text for p in doc.paragraphs)
    assert source in text
    pdf = export_document("Fixture", source, "pdf")
    with fitz.open(stream=pdf, filetype="pdf") as doc:
        text = "\n".join(p.get_text() for p in doc)
        assert r"\(P=VI\)" in text and r"\(R=V/I\)" in text


def test_markdown_formatting_survives_saved_document_exports():
    source = "Use ~~old part~~ instead.\n\nRated voltage\n:   Voltage during normal operation."
    html = export_document("Fixture", source, "html").decode()
    assert "<del>old part</del>" in html
    assert "<dt>Rated voltage</dt>" in html and "<dd>Voltage during normal operation.</dd>" in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    assert any(r.text == "old part" and r.font.strike for p in doc.paragraphs for r in p.runs)
    assert any(p.text == "Rated voltage" and p.runs[0].bold for p in doc.paragraphs)
    assert any(p.text == "Voltage during normal operation." for p in doc.paragraphs)
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        text = "\n".join(p.get_text() for p in pdf)
        assert "old part" in text and "Rated voltage" in text and "Voltage during normal operation." in text


def test_saved_markdown_task_states_survive_exports():
    source = "- [ ] Inspect panel\n- [x] Record result"
    html = export_document("Fixture", source, "html").decode()
    assert '<span class="notes-task-marker">[ ]</span> Inspect panel' in html
    assert '<span class="notes-task-marker">[x]</span> Record result' in html
    assert "<input" not in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    assert any("[ ] Inspect panel" in p.text for p in doc.paragraphs)
    assert any("[x] Record result" in p.text for p in doc.paragraphs)
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        text = "\n".join(p.get_text() for p in pdf)
        assert "[ ] Inspect panel" in text and "[x] Record result" in text


def test_footnotes_survive_saved_document_exports():
    source = "Check panel.[^check] Repeat.[^check]\n\n[^check]: Follow procedure."
    html = export_document("Fixture", source, "html").decode()
    assert html.count("<sup>[1]</sup>") == 2
    assert "Footnotes" in html and "Follow procedure." in html
    assert "href=\"#fn" not in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    assert sum(r.text == "[1]" and r.font.superscript is True for p in doc.paragraphs for r in p.runs) == 2
    assert any(p.text == "1. Follow procedure." for p in doc.paragraphs)
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        text = "\n".join(p.get_text() for p in pdf)
        assert text.count("[1]") == 2
        assert "Footnotes" in text and "Follow procedure." in text


def test_extended_inline_formatting_survives_markdown_exports():
    from docx.enum.text import WD_COLOR_INDEX
    source = "==Review **now**== <u>underline</u> H<sub>2</sub>O x<sup>3</sup>."
    html = export_document("Fixture", source, "html").decode()
    assert "<mark>Review <strong>now</strong></mark>" in html
    assert "<u>underline</u> H<sub>2</sub>O x<sup>3</sup>" in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    runs = {r.text:r for p in doc.paragraphs for r in p.runs}
    assert runs["now"].bold and runs["now"].font.highlight_color == WD_COLOR_INDEX.YELLOW
    assert runs["underline"].underline and runs["2"].font.subscript and runs["3"].font.superscript
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        text = "".join("".join(p.get_text().split()) for p in pdf)
        assert "ReviewnowunderlineH2Ox3." in text


def test_markdown_callouts_survive_formatted_exports():
    from docx.shared import RGBColor
    source = "> [!WARNING]\n> Inspect **panel**.\n>\n> - Record result.\n\n> Ordinary quote."
    html = export_document("Fixture", source, "html").decode()
    assert '<blockquote class="notes-callout-warning">' in html
    assert "<strong>Warning</strong>" in html
    assert "Inspect <strong>panel</strong>." in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    label = next(p for p in doc.paragraphs if p.text == "Warning")
    assert label.runs[0].bold and label.runs[0].font.color.rgb == RGBColor.from_string("965B09")
    assert any(p.text == "Inspect panel." for p in doc.paragraphs)
    assert any("Record result." in p.text for p in doc.paragraphs)
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        text = "\n".join(p.get_text() for p in pdf)
        assert all(word in text for word in ("Warning", "Inspect panel.", "Record result.", "Ordinary quote."))


def test_collapsed_markdown_sections_always_export_expanded():
    source = (
        '<details markdown="1">\n<summary>Reference</summary>\n\n'
        '**Hidden body.**\n\n- Supporting evidence.\n\n'
        '<details open markdown="1">\n<summary>Nested reference</summary>\n\n'
        'Nested body.\n\n</details>\n\n</details>\n\nAfter section.'
    )
    html = export_document("Fixture", source, "html").decode()
    assert html.count('<div class="notes-expanded-section">') == 2
    assert "<details" not in html and "<summary" not in html
    assert "<strong>Hidden body.</strong>" in html and "Nested body." in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    paras = {p.text:p for p in doc.paragraphs}
    assert paras["Reference"].runs[0].bold and paras["Nested reference"].runs[0].bold
    assert paras["Hidden body."].runs[0].bold
    assert any("Supporting evidence." in p.text for p in doc.paragraphs)
    assert "Nested body." in paras and "After section." in paras
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        text = "\n".join(p.get_text() for p in pdf)
        assert all(phrase in text for phrase in ("Reference", "Hidden body.", "Supporting evidence.", "Nested reference", "Nested body.", "After section."))


def test_contents_and_print_break_survive_markdown_exports():
    source = "[TOC]\n\n# First\n\n## Child\n\nFirst page text.\n\n[PAGEBREAK]\n\n# Second\n\nSecond page text."
    html = export_document("Fixture", source, "html").decode()
    assert '<div class="notes-generated-toc">' in html
    assert '<div class="notes-page-break"></div>' in html
    assert '<a href="#notes-heading-1">First</a>' in html
    assert '<a href="#notes-heading-2">Child</a>' in html
    assert '<h2 id="notes-heading-2">Child</h2>' in html
    doc = Document(BytesIO(export_document("Fixture", source, "docx")))
    assert len(doc.element.xpath(".//w:br[@w:type='page']")) == 1
    assert any(p.text == "• Child" for p in doc.paragraphs)
    assert len(doc.element.xpath(".//w:bookmarkStart")) == 3
    assert len(doc.element.xpath(".//w:hyperlink")) == 3
    assert len(doc.element.xpath(".//w:instrText")) == 1
    with fitz.open(stream=export_document("Fixture", source, "pdf"), filetype="pdf") as pdf:
        assert pdf.get_toc() == [[1, "First", 1], [2, "Child", 1], [1, "Second", 2]]
        assert [link["page"] for link in pdf[0].get_links()] == [0, 0, 1]
        assert len(pdf) == 2
        assert "First page text." in pdf[0].get_text()
        assert "Second page text." not in pdf[0].get_text()
        assert "Second page text." in pdf[1].get_text()


def test_front_matter_properties_in_formatted_exports():
    source = ("---\ntitle: Technical report\nauthor: Gez\nsubject: Inspection\n"
              "description: Panel report\nkeywords: panel, safety\nversion: 2.1\n"
              "status: Draft\ndate: 2026-12-23\n---\n\n# Check\n\nBody text.")
    html = export_document("Library title", source, "html").decode()
    assert '<meta name="author" content="Gez">' in html
    assert '<meta name="version" content="2.1">' in html
    assert '<td>2026-12-23</td>' in html
    assert "<h1>Library title</h1>" in html
    doc = Document(BytesIO(export_document("Library title", source, "docx")))
    assert doc.core_properties.title == "Technical report"
    assert doc.core_properties.author == "Gez"
    assert doc.core_properties.subject == "Inspection"
    assert doc.core_properties.comments == "Panel report"
    assert doc.core_properties.version == "2.1"
    assert doc.core_properties.content_status == "Draft"
    assert any(c.text == "2026-12-23" for table in doc.tables for row in table.rows for c in row.cells)
    with fitz.open(stream=export_document("Library title", source, "pdf"), filetype="pdf") as pdf:
        assert pdf.metadata["title"] == "Technical report"
        assert pdf.metadata["author"] == "Gez"
        assert pdf.metadata["subject"] == "Inspection"
        assert pdf.metadata["keywords"] == "panel, safety"
        text = "\n".join(p.get_text() for p in pdf)
        assert "Panel report" in text and "2026-12-23" in text and "Body text." in text
