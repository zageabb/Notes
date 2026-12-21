"""Synthetic access fixtures; no production identities or secrets."""
from io import BytesIO

import pytest

from notes_app import create_app

OWNER = "owner@example.invalid"
TOKEN = "test_only_assertion_" + "x" * 32
ORIGIN = "https://notes.example.invalid"
PROXY = {
    "X-UDA-User": OWNER.upper(),
    "X-Notes-Proxy-Assertion": TOKEN,
    "X-Forwarded-Host": "notes.example.invalid",
    "X-Forwarded-Proto": "https",
    "X-Forwarded-Prefix": "/apps/notes",
}
WRITE = {**PROXY, "X-Notes-Request": "1", "Origin": ORIGIN, "Sec-Fetch-Site": "same-origin"}


def config(tmp_path):
    return {
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
        "UPLOAD_FOLDER": str(tmp_path / "uploads"),
        "NOTES_AUTH_MODE": "uda-owner",
        "NOTES_UDA_OWNER": OWNER,
        "NOTES_UDA_ASSERTION": TOKEN,
        "NOTES_PUBLIC_ORIGIN": ORIGIN,
    }


@pytest.fixture
def app(tmp_path):
    return create_app(config(tmp_path))


@pytest.mark.parametrize("change", [
    {"NOTES_AUTH_MODE": "unknown"},
    {"NOTES_UDA_OWNER": ""},
    {"NOTES_UDA_OWNER": "one@example.invalid,two@example.invalid"},
    {"NOTES_UDA_ASSERTION": "weak"},
    {"NOTES_PUBLIC_ORIGIN": "http://notes.example.invalid"},
    {"NOTES_PUBLIC_ORIGIN": ORIGIN + "/apps/notes"},
])
def test_invalid_configuration_fails_closed(tmp_path, change):
    with pytest.raises(ValueError):
        create_app({**config(tmp_path), **change})
    assert not (tmp_path / "test.db").exists()


def test_every_application_route_requires_proxy_and_owner(app):
    client = app.test_client()
    # Cover every current registered route, including future additions, static legacy
    # images, v2/v3, downloads, export, search, attachment, AI, import and mutations.
    for rule in app.url_map.iter_rules():
        path = rule.rule.replace("<int:note_id>", "1").replace("<int:revision_id>", "1").replace("<int:attachment_id>", "1").replace("<int:notebook_id>", "1").replace("<int:section_id>", "1").replace("<path:filename>", "images/test.png")
        if rule.endpoint == "notes.health":
            assert client.get(path).status_code == 200
            continue
        for method in rule.methods:
            assert client.open(path, method=method).status_code == 401, (path, method)
            assert client.open(path, method=method, headers={**PROXY, "X-UDA-User": "other@example.invalid"}).status_code == 403, (path, method)


def test_proxy_assertion_and_owner_identity(app):
    client = app.test_client()
    path = "/api/v3/identity"
    assert client.get(path, headers={"X-UDA-User": OWNER}).status_code == 401
    assert client.get(path, headers={**PROXY, "X-Notes-Proxy-Assertion": "wrong"}).status_code == 401
    assert client.get(path, headers={**PROXY, "X-UDA-User": ""}).status_code == 401
    assert client.get(path, headers={**PROXY, "X-UDA-User": OWNER + ",other@example.invalid"}).status_code == 401
    # Forwarded client IP cannot turn a non-loopback peer into a trusted proxy.
    assert client.get(path, headers={**PROXY, "X-Forwarded-For": "127.0.0.1"}, environ_overrides={"REMOTE_ADDR": "192.0.2.10"}).status_code == 401
    response = client.get(path, headers=PROXY)
    assert response.json == {"mode": "uda-owner", "principal": OWNER, "multiuser": False}
    assert response.headers["Cache-Control"] == "no-store"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["X-Frame-Options"] == "DENY"
    assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"
    assert "Access-Control-Allow-Origin" not in response.headers
    html = client.get("/", headers=PROXY)
    assert html.status_code == 200
    assert '<base href="/apps/notes/">' in html.text
    assert "cdn.jsdelivr.net" not in html.text


def test_csrf_gate_preserves_note_and_import(app, monkeypatch):
    client = app.test_client()
    payload = {"title": "Synthetic", "content": "Original"}
    assert client.post("/api/notes", json=payload, headers=PROXY).status_code == 403
    assert client.post("/api/notes", json=payload, headers={**WRITE, "Origin": "https://other.example.invalid"}).status_code == 403
    assert client.post("/api/notes", json=payload, headers={**WRITE, "Origin": "null"}).status_code == 403
    assert client.post("/api/notes", json=payload, headers={**WRITE, "Sec-Fetch-Site": "cross-site"}).status_code == 403
    assert client.get("/api/search", headers=PROXY).json == []
    note = client.post("/api/notes", json=payload, headers=WRITE)
    assert note.status_code == 201
    note_id = note.json["id"]
    assert client.patch(f"/api/notes/{note_id}", json={"content": "Changed"}, headers=PROXY).status_code == 403
    assert client.get(f"/api/notes/{note_id}", headers=PROXY).json["content"] == "Original"
    assert client.post("/api/v3/import/markdown", data={"files": (BytesIO(b"# Import"), "a.md")}, headers=PROXY).status_code == 403
    assert client.post("/api/v3/import/markdown", data={"files": (BytesIO(b"# Import"), "a.md")}, headers=WRITE).status_code == 201
    called = []
    monkeypatch.setattr("notes_app.routes.ollama_models", lambda *a, **kw: called.append(True) or [])
    assert client.get("/api/ai/models", headers=PROXY).status_code == 403
    assert not called
    assert client.post("/api/ai/chat", json={}, headers=PROXY).status_code == 403
    upload = client.post(f"/api/notes/{note_id}/attachments", data={"file": (BytesIO(b"test"), "a.txt")}, headers=WRITE)
    assert upload.status_code == 201
    attachment = client.get(f"/attachments/{upload.json['id']}", headers=PROXY)
    assert attachment.status_code == 200
    assert attachment.headers["Content-Disposition"].startswith("attachment;")
    assert attachment.data == b"test"
    assert client.get("/export/backup.zip", headers=PROXY).status_code == 200


def test_default_legacy_compatibility(tmp_path):
    app = create_app({**config(tmp_path), "NOTES_AUTH_MODE": "legacy"})
    client = app.test_client()
    assert client.get("/api/v3/identity").json == {"mode": "legacy", "principal": None, "multiuser": False}
    assert client.post("/api/notes", json={"title": "Legacy"}).status_code == 201
