import sqlite3

import pytest

from notes_app import create_app
from notes_app.models import Note, Notebook


@pytest.fixture()
def app(tmp_path):
    return create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "MAX_CONTENT_LENGTH": 5 * 1024 * 1024,
    })


@pytest.fixture()
def client(app):
    return app.test_client()


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json()["version"] == "2.0.1"


def test_create_update_search_and_restore(client):
    created = client.post(
        "/api/notes",
        json={
            "title": "SAP VIM",
            "content": "Invoice workflow and procurement notes",
            "tags": ["SAP", "VIM"],
        },
    )
    assert created.status_code == 201
    note_id = created.get_json()["id"]

    updated = client.patch(
        f"/api/notes/{note_id}",
        json={"content": "Invoice workflow and GRN matching", "pinned": True},
    )
    assert updated.status_code == 200
    assert updated.get_json()["pinned"] is True

    search = client.get("/api/search?q=GRN")
    assert search.status_code == 200
    assert any(row["id"] == note_id for row in search.get_json())

    trashed = client.post(f"/api/notes/{note_id}/trash")
    assert trashed.status_code == 200
    trash = client.get("/api/search?view=trash").get_json()
    assert any(row["id"] == note_id for row in trash)

    restored = client.post(f"/api/notes/{note_id}/restore")
    assert restored.status_code == 200
    assert restored.get_json()["deleted"] is False


def test_note_must_be_trashed_before_permanent_delete(client):
    created = client.post("/api/notes", json={"title": "Temporary"}).get_json()
    note_id = created["id"]

    blocked = client.delete(f"/api/notes/{note_id}")
    assert blocked.status_code == 409

    assert client.post(f"/api/notes/{note_id}/trash").status_code == 200
    deleted = client.delete(f"/api/notes/{note_id}")
    assert deleted.status_code == 200
    assert client.get(f"/api/notes/{note_id}").status_code == 404


def test_delete_notebook_moves_notes_to_inbox(client, app):
    notebook = client.post("/api/notebooks", json={"name": "Old project"})
    assert notebook.status_code == 201
    notebook_id = notebook.get_json()["id"]
    note = client.post("/api/notes", json={"title": "Keep me", "notebook_id": notebook_id})
    note_id = note.get_json()["id"]

    deleted = client.delete(f"/api/notebooks/{notebook_id}")
    assert deleted.status_code == 200
    assert deleted.get_json()["moved_notes"] == 1

    moved = client.get(f"/api/notes/{note_id}").get_json()
    assert moved["notebook"] == "Inbox"
    assert moved["notebook_id"] == deleted.get_json()["inbox"]["id"]

    with app.app_context():
        assert Notebook.query.get(notebook_id) is None


def test_inbox_notebook_cannot_be_deleted(client, app):
    with app.app_context():
        inbox_id = Notebook.query.filter_by(name="Inbox").first().id

    response = client.delete(f"/api/notebooks/{inbox_id}")
    assert response.status_code == 409
    assert response.get_json()["error"] == "Inbox cannot be deleted."


def test_markdown_render_is_sanitised(client):
    response = client.post(
        "/api/markdown/render",
        json={
            "content": "# Hello\n\n<script>alert(1)</script>\n\n|A|B|\n|-|-|\n|1|2|",
        },
    )
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert "<h1>Hello</h1>" in html
    assert "<script>" not in html
    assert "<table>" in html


def test_default_inbox_exists(app):
    with app.app_context():
        assert Notebook.query.filter_by(name="Inbox").first() is not None


def test_v1_database_is_migrated_without_losing_notes(tmp_path):
    db_path = tmp_path / "legacy-notes.db"
    connection = sqlite3.connect(db_path)
    connection.execute(
        "CREATE TABLE note ("
        "id INTEGER PRIMARY KEY, "
        "title VARCHAR(100) NOT NULL, "
        "content TEXT NOT NULL, "
        "image VARCHAR(200)"
        ")"
    )
    connection.execute(
        "INSERT INTO note (id, title, content, image) VALUES (?, ?, ?, ?)",
        (1, "Legacy note", "Original content", "old-image.png"),
    )
    connection.commit()
    connection.close()

    migrated = create_app({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
        "UPLOAD_FOLDER": str(tmp_path / "migrated-uploads"),
    })

    with migrated.app_context():
        note = Note.query.get(1)
        assert note is not None
        assert note.title == "Legacy note"
        assert note.content == "Original content"
        assert note.image == "old-image.png"
        assert note.notebook is not None
        assert note.notebook.name == "Inbox"
        assert note.created_at is not None
        assert note.updated_at is not None


def test_ai_server_and_model_can_be_tested_before_saving(client, monkeypatch):
    calls = {}

    class FakeResponse:
        def __init__(self, payload):
            self.payload = payload

        def raise_for_status(self):
            return None

        def json(self):
            return self.payload

    def fake_get(url, timeout):
        calls["models_url"] = url
        calls["models_timeout"] = timeout
        return FakeResponse({"models": [{"name": "qwen2.5-coder:7b"}]})

    def fake_post(url, json, timeout):
        calls["generate_url"] = url
        calls["generate_payload"] = json
        calls["generate_timeout"] = timeout
        return FakeResponse({"response": "Notes AI ready"})

    monkeypatch.setattr("notes_app.services.requests.get", fake_get)
    monkeypatch.setattr("notes_app.services.requests.post", fake_post)

    server = "http://10.0.0.8:11434"
    models = client.get(f"/api/ai/models?url={server}")
    assert models.status_code == 200
    assert models.get_json()["models"] == ["qwen2.5-coder:7b"]
    assert calls["models_url"] == f"{server}/api/tags"

    tested = client.post(
        "/api/ai/test",
        json={
            "ollama_url": server,
            "model": "qwen2.5-coder:7b",
            "timeout_seconds": 45,
        },
    )
    assert tested.status_code == 200
    assert tested.get_json()["model"] == "qwen2.5-coder:7b"
    assert tested.get_json()["ollama_url"] == server
    assert calls["generate_url"] == f"{server}/api/generate"
    assert calls["generate_payload"]["model"] == "qwen2.5-coder:7b"
    assert calls["generate_timeout"] == 45


def test_all_notes_ai_search_handles_conversational_question(app):
    from notes_app.services import context_for_ai, search_notes_for_ai

    with app.app_context():
        inbox = Notebook.query.filter_by(name="Inbox").first()
        sap = Note(
            title="SAP VIM payment terms",
            content="Notes about invoice workflow, GRN matching and supplier payment terms.",
            notebook_id=inbox.id,
        )
        unrelated = Note(
            title="Camper electrics",
            content="Solar panel and MPPT wiring notes.",
            notebook_id=inbox.id,
        )
        db = __import__("notes_app.models", fromlist=["db"]).db
        db.session.add_all([sap, unrelated])
        db.session.commit()

        matches = search_notes_for_ai("What have I written about SAP VIM?", limit=12)
        assert sap.id in [note.id for note in matches]
        assert unrelated.id not in [note.id for note in matches]

        context = context_for_ai(None, "What have I written about SAP VIM?", "all")
        assert "SAP VIM payment terms" in context
        assert "invoice workflow" in context


def test_all_notes_ai_search_can_match_attachment_text(app):
    from notes_app.models import Attachment, db
    from notes_app.services import search_notes_for_ai

    with app.app_context():
        inbox = Notebook.query.filter_by(name="Inbox").first()
        note = Note(title="Supplier meeting", content="General meeting notes", notebook_id=inbox.id)
        db.session.add(note)
        db.session.flush()
        db.session.add(Attachment(
            note_id=note.id,
            original_name="vim.txt",
            stored_name="test-vim.txt",
            mime_type="text/plain",
            size_bytes=20,
            extracted_text="OpenText VIM invoice exception workflow",
        ))
        db.session.commit()

        matches = search_notes_for_ai("find my OpenText VIM information", limit=12)
        assert note.id in [row.id for row in matches]


def test_mobile_pwa_shell_and_assets(client):
    page = client.get("/")
    assert page.status_code == 200
    assert b'data-mobile-tab="notes"' in page.data
    assert b'data-mobile-tab="ai"' in page.data
    assert b'manifest.webmanifest' in page.data
    manifest = client.get("/static/manifest.webmanifest")
    assert manifest.status_code == 200
    assert b'"display": "standalone"' in manifest.data
    assert client.get("/static/icons/notes.svg").status_code == 200
    for size in (192, 512):
        icon = client.get(f"/static/icons/notes-{size}.png")
        assert icon.status_code == 200
        assert icon.data.startswith(b"\x89PNG\r\n\x1a\n")
    worker = client.get("/sw.js")
    assert worker.status_code == 200
    assert b"self.addEventListener" in worker.data
    assert "javascript" in worker.content_type



def test_inline_equation_preview_preserves_text_without_executing_markup(client):
    source = (
        r"Voltage \(\frac{V}{I}=R\) and **power \(P=VI\)**. Price $12 and $30." "\n\n"
        r"Literal `\(not_math\)`." "\n\n"
        r"Markup \(<img src=x onerror=alert(1)>\)." "\n\n"
        "```python\n" r"\(not_math\)" "\n```\n"
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert html.count('class="notes-inline-equation"') == 3
    assert r'<span class="notes-inline-equation">\(\frac{V}{I}=R\)</span>' in html
    assert r'<strong>power <span class="notes-inline-equation">\(P=VI\)</span></strong>' in html
    assert r"<code>\(not_math\)</code>" in html
    assert r'<code class="language-python">\(not_math\)' in html
    assert "$12 and $30" in html
    assert "<img" not in html
    assert "&lt;img" in html


def test_markdown_strike_and_definitions_are_sanitized(client):
    source = (
        "Use ~~old **part**~~ instead. " r"Escaped \~\~literal\~\~. " "`~~code~~`.\n\n"
        "Rated voltage\n:   Voltage during normal operation.\n\n"
        "Current\n:   Flow of electric charge.\n\n"
        "```text\n~~code block~~\n```\n\n"
        '<del onclick="alert(1)">removed</del>\n'
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert "<del>old <strong>part</strong></del>" in html
    assert "~~literal~~" in html and "<del>literal</del>" not in html
    assert "<code>~~code~~</code>" in html and "~~code block~~" in html
    assert "<dt>Rated voltage</dt>" in html and "<dd>Voltage during normal operation.</dd>" in html
    assert "<dt>Current</dt>" in html and "<dd>Flow of electric charge.</dd>" in html
    assert "<del>removed</del>" in html and "onclick" not in html


def test_markdown_task_markers_preserve_literal_state_and_inline_formatting(client):
    source = (
        "- [ ] **Inspect panel**\n- [X] Record result\n- ordinary [x] text\n\n"
        "1. [x] ordered\n\n"
        r"\[x] standalone" "\n\n"
        "- `[x] code`\n- [x]without separator\n\n"
        "```text\n- [x] fenced code\n```\n"
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert html.count('class="notes-task-marker"') == 3
    assert '<span class="notes-task-marker">[ ]</span> <strong>Inspect panel</strong>' in html
    assert '<span class="notes-task-marker">[X]</span> Record result' in html
    assert '<span class="notes-task-marker">[x]</span> ordered' in html
    assert "<code>[x] code</code>" in html
    assert "- [x] fenced code" in html and "[x]without separator" in html
    assert "<input" not in html


def test_static_footnotes_preserve_repeated_references_and_formatting(client):
    source = (
        "Check panel.[^check] Repeat.[^check] Other.[^other] Undefined.[^missing]\n\n"
        r"Escaped \[^check] and literal `[^check]`." "\n\n"
        "[^check]: Follow **procedure**.\n"
        "[^other]: Record the result.\n\n"
        "```text\n[^check]\n```\n"
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert html.count("<sup>[1]</sup>") == 2
    assert html.count("<sup>[2]</sup>") == 1
    assert '<div class="footnote">' in html
    assert "<strong>Footnotes</strong>" in html
    assert html.count("Follow <strong>procedure</strong>.") == 1
    assert "Record the result." in html
    assert "[^missing]" in html and "<code>[^check]</code>" in html
    assert "href=\"#fn" not in html and "footnote-backref" not in html
    assert "id=\"fn" not in html


def test_extended_inline_markup_is_safe_and_code_stays_literal(client):
    source = (
        "==Review **now**== <u onclick=\"alert(1)\">underline</u> "
        "H<sub style=\"color:red\">2</sub>O x<sup id=\"unsafe\">3</sup> "
        "<mark class=\"unknown\">explicit</mark>.\n\n"
        r"Escaped \=\=literal\=\=; " "`==code== <u>code</u>`.\n\n"
        "```text\n==fenced== <mark>literal</mark>\n```\n\n"
        "Setext heading\n======\n"
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert "<mark>Review <strong>now</strong></mark>" in html
    assert "<u>underline</u>" in html and "H<sub>2</sub>O x<sup>3</sup>" in html
    assert "<mark>explicit</mark>" in html
    assert "onclick" not in html and "style=" not in html and 'id="unsafe"' not in html and 'class="unknown"' not in html
    assert "==literal==" in html and "<mark>literal</mark>" not in html
    assert "<code>==code== &lt;u&gt;code&lt;/u&gt;</code>" in html
    assert "==fenced== &lt;mark&gt;literal&lt;/mark&gt;" in html
    assert "<h1>Setext heading</h1>" in html


def test_markdown_callouts_are_labelled_and_sanitized(client):
    source = (
        "> [!NOTE]\n> Read **instructions**.\n>\n> - Record result.\n\n"
        "> [!TIP]\n> Tip body.\n\n> [!IMPORTANT]\n> Important body.\n\n"
        "> [!WARNING]\n> Warning body.\n\n> [!CAUTION]\n> Caution body.\n\n"
        "> [!UNKNOWN]\n> Ordinary body.\n\n"
        "> " r"\[!NOTE]" "\n> Escaped marker.\n\n"
        "> `[!TIP]`\n\n"
        "```text\n> [!WARNING]\n```\n\n"
        '<blockquote class="arbitrary" onclick="alert(1)">Raw quote.</blockquote>'
    )
    r = client.post("/api/markdown/render", json={"content": source})
    assert r.status_code == 200
    html = r.get_json()["html"]
    for kind, label in (("note", "Note"), ("tip", "Tip"), ("important", "Important"), ("warning", "Warning"), ("caution", "Caution")):
        assert html.count(f'class="notes-callout-{kind}"') == 1
        assert f"<strong>{label}</strong>" in html
    assert "Read <strong>instructions</strong>." in html
    assert "<li>Record result.</li>" in html
    assert "[!UNKNOWN]" in html and "[!NOTE]" in html
    assert "<code>[!TIP]</code>" in html
    assert "&gt; [!WARNING]" in html
    assert 'class="arbitrary"' not in html and "onclick" not in html


def test_callout_boundaries_do_not_split_quoted_paragraphs(client):
    source = (
        "> [!NOTE]\n> Body.\n>\n> [!TIP]\n> Literal second paragraph.\n\n"
        "> [!CAUTION]\n> Another callout.\n\n"
        "> Ordinary quote one.\n\n> Ordinary quote two."
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert html.count('class="notes-callout-note"') == 1
    assert html.count('class="notes-callout-caution"') == 1
    assert 'class="notes-callout-tip"' not in html and "[!TIP]" in html
    assert html.count("<blockquote>") == 1
    assert html.count("</blockquote>") == 3


def test_markdown_details_are_native_and_allow_only_open(client):
    import re
    source = (
        '<details markdown="1" id="unsafe" name="group" onclick="alert(1)" style="color:red">\n'
        '<summary class="unsafe">Reference</summary>\n\n'
        '**Hidden body.**\n\n- Supporting evidence.\n\n'
        '<details open markdown="1">\n<summary>Nested reference</summary>\n\nNested **body**.\n\n</details>\n\n'
        '</details>\n\n'
        '<details><summary>Plain HTML</summary><p>Plain body.</p></details>\n\n'
        '```html\n<details><summary>Literal</summary></details>\n```'
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert html.count("<details") == 3
    assert "<details>" in html and re.search(r'<details\s+open(?:="[^"]*")?>', html)
    assert "<summary>Reference</summary>" in html
    assert "<strong>Hidden body.</strong>" in html
    assert "<li>Supporting evidence.</li>" in html
    assert "<summary>Nested reference</summary>" in html and "Nested <strong>body</strong>." in html
    assert "<summary>Plain HTML</summary>" in html
    assert "onclick" not in html and 'style="color:red"' not in html and 'name="group"' not in html and 'id="unsafe"' not in html and 'class="unsafe"' not in html
    assert "&lt;details&gt;&lt;summary&gt;Literal&lt;/summary&gt;&lt;/details&gt;" in html


def test_document_layout_markers_are_explicit_and_bounded(client):
    source = (
        "[TOC]\n\n# First\n\n## **Child**\n\nFirst page.\n\n[PAGEBREAK]\n\n"
        "# Second\n\nSecond page.\n\n[TOC]\n\n"
        r"\[PAGEBREAK]" "\n\n> [TOC]\n\n```text\n[TOC]\n[PAGEBREAK]\n```"
    )
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert html.count('class="notes-generated-toc"') == 1
    assert html.count('class="notes-page-break"') == 1
    assert '<span class="notes-toc-entry" data-notes-heading="1">First</span>' in html
    assert '<span class="notes-toc-entry" data-notes-heading="2">Child</span>' in html
    assert '<h1 data-notes-heading="3">Second</h1>' in html
    assert "<strong>Contents</strong>" in html
    assert "[TOC]" in html and "[PAGEBREAK]" in html
    assert '<code class="language-text">[TOC]' in html


def test_toc_navigation_keys_are_local_and_canonical(client):
    source = "[TOC]\n\n# Repeated\n\n# Repeated\n\n<h2 data-notes-heading=\"999\" id=\"untrusted\">Raw</h2>"
    response = client.post("/api/markdown/render", json={"content": source})
    assert response.status_code == 200
    html = response.get_json()["html"]
    assert '<h1 data-notes-heading="1">Repeated</h1>' in html
    assert '<h1 data-notes-heading="2">Repeated</h1>' in html
    assert 'data-notes-heading="999"' not in html and 'id="untrusted"' not in html
    assert 'href="#notes-heading' not in html


def test_metadata_preview_and_markdown_export_preserve_source(client):
    source = '---\nauthor: "<img src=x onerror=alert(1)>"\nversion: 2.1\n---\n\n# Body\n'
    html = client.post("/api/markdown/render", json={"content": source}).get_json()["html"]
    assert "<th>Author</th>" in html and "&lt;img" in html
    assert "<img" not in html and "<h1>Body</h1>" in html
    unsupported = "---\nauthor: [A, B]\n---\nBody"
    fallback = client.post("/api/markdown/render", json={"content": unsupported}).get_json()["html"]
    assert "author: [A, B]" in fallback and "Document property" not in fallback
    note = client.post("/api/notes", json={"title": "Metadata fixture", "content": source}).get_json()
    exported = client.get(f"/export/note/{note['id']}.md").get_data(as_text=True)
    assert exported.startswith(source.split("\n\n# Body")[0])
    assert "# Metadata fixture" in exported and "# Body" in exported
    assert client.get(f"/api/notes/{note['id']}").get_json()["content"] == source
