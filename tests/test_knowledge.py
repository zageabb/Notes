"""Packaged built-in reference lookup and safe AI context (no real model)."""
from notes_app.knowledge import capability_registry, knowledge_context, passages, search_knowledge


def test_seed_and_runtime_registry_are_versioned():
    refs = passages()
    assert len(refs) == 18
    assert len({r.citation for r in refs}) == 18
    assert all(r.content and r.version for r in refs)
    registry = capability_registry()
    assert len({c["id"] for c in registry["features"]}) == len(registry["features"])
    by_id = {c["id"]: c for c in registry["features"]}
    assert by_id["math"]["preview"] == "supported"
    assert by_id["inline-math"]["preview"] == "partial"
    assert by_id["inline-math"]["word_export"] == "partial"
    assert by_id["definitions"]["preview"] == "supported"
    assert by_id["footnotes"]["preview"] == "supported"
    assert by_id["footnotes"]["word_export"] == "partial"
    assert "Static endnotes" in by_id["footnotes"]["notes"]
    assert by_id["callouts"]["preview"] == "supported"
    assert by_id["collapsible"]["preview"] == "supported"
    assert by_id["toc-page-breaks"]["preview"] == "supported"
    assert "[PAGEBREAK]" in by_id["toc-page-breaks"]["notes"]
    assert "own pane" in by_id["toc-page-breaks"]["notes"]
    assert "Update Field" in by_id["toc-page-breaks"]["notes"]
    assert "bookmarks" in by_id["toc-page-breaks"]["notes"]
    assert by_id["metadata"]["preview"] == "supported"
    assert by_id["metadata"]["word_export"] == "partial"
    assert "Library title" in by_id["metadata"]["notes"]
    assert by_id["collapsible"]["html_export"] == "supported"
    assert "always expand" in by_id["collapsible"]["notes"]
    assert by_id["callouts"]["html_export"] == "supported"
    assert "[!CAUTION]" in by_id["callouts"]["notes"]
    assert by_id["tasks"]["preview"] == "supported"
    assert "read-only" in by_id["tasks"]["notes"]
    assert by_id["strikethrough"]["word_export"] == "partial"
    assert "==text==" in by_id["strikethrough"]["notes"]
    assert "<sub>" in by_id["strikethrough"]["notes"]
    assert "inline equation PNGs" in by_id["inline-math"]["notes"]
    assert by_id["graphviz"]["preview"] == "unsupported"
    assert by_id["tables"]["word_export"] == "supported"
    assert by_id["mermaid"]["pdf_export"] == "partial"
    assert by_id["export"]["html_export"] == "partial"
    assert "Technical report" in by_id["export"]["notes"]
    assert "cover" in by_id["export"]["notes"]
    assert "browser-local" in by_id["export"]["notes"]
    assert "never overwrite" in by_id["export"]["notes"]
    assert "live style sample" in by_id["export"]["notes"]
    assert "corporate logo" in by_id["export"]["notes"]
    assert "Include logo when saving profile" in by_id["export"]["notes"]
    assert "Classic, Compact or Report" in by_id["export"]["notes"]
    assert "running headers may repeat" in by_id["export"]["notes"]
    assert "Server templates are a separate" in by_id["export"]["notes"]
    assert "New from template" in by_id["export"]["notes"]
    assert "server content library" in by_id["export"]["notes"]
    assert "Apply associated profile" in by_id["export"]["notes"]
    assert "exportprofile" in by_id["metadata"]["notes"]
    assert "Generate print preview" in by_id["export"]["notes"]
    assert "main Markdown preview is unchanged" in by_id["export"]["notes"]
    assert all(cap in by_id for p in refs for cap in p.capability_ids)


def test_search_rank_and_context_limits():
    assert search_knowledge("table")[0].section_id == "4"
    assert search_knowledge("zzzzzzzz") == []
    text, refs = knowledge_context("how do equations render in Markdown")
    assert len(text) <= 10000 and 0 < len(refs) <= 4
    assert all(ref["citation"] in text for ref in refs)
    assert "Runtime capability registry" in text
    assert knowledge_context("zzzzzzzz") == ("", [])


def test_knowledge_api_offline_and_ai_scope(tmp_path, monkeypatch):
    from notes_app import create_app
    app = create_app({"TESTING": True, "SQLALCHEMY_DATABASE_URI": f"sqlite:///{tmp_path / 'test.db'}",
                      "UPLOAD_FOLDER": str(tmp_path / "uploads")})
    c = app.test_client()
    note = c.post("/api/notes", json={"title": "Private fixture", "content": "UNRELATED_PRIVATE_CANARY"}).json
    listed = c.get("/api/v3/knowledge?q=table")
    assert listed.status_code == 200
    ref = listed.json["results"][0]
    detail = c.get(f"/api/v3/knowledge/{ref['article_id']}/{ref['section_id']}").json
    assert detail["citation"] == ref["citation"] and "| Component |" in detail["content"]
    assert "UNRELATED_PRIVATE_CANARY" not in str(listed.json)
    assert c.get("/api/v3/knowledge/unknown/4").status_code == 404
    assert c.get("/api/v3/knowledge/markdown-cheat-sheet/unknown").status_code == 404
    assert c.get("/api/v3/knowledge?q="+"x"*501).status_code == 400
    prompts = []
    def model(prompt, **kwargs):
        prompts.append((prompt, kwargs))
        return "Synthetic answer"
    monkeypatch.setattr("notes_app.routes.ollama_generate", model)
    response = c.post("/api/ai/chat", json={"message": "How do I make a table?", "scope": "knowledge", "note_id": note["id"]})
    assert response.status_code == 200 and response.json["references"]
    assert "UNRELATED_PRIVATE_CANARY" not in prompts[-1][0]
    assert all(r["citation"] in prompts[-1][0] for r in response.json["references"])
    response = c.post("/api/ai/chat", json={"message": "table", "scope": "current", "note_id": note["id"], "include_knowledge": False})
    assert response.json == {"answer": "Synthetic answer"}
    assert "UNRELATED_PRIVATE_CANARY" in prompts[-1][0] and "BUILT-IN REFERENCE DATA" not in prompts[-1][0]
    response = c.post("/api/ai/chat", json={"message": "table", "scope": "current", "note_id": note["id"], "include_knowledge": True})
    assert "UNRELATED_PRIVATE_CANARY" in prompts[-1][0] and response.json["references"]
    response = c.post("/api/ai/chat", json={"message": "zzzzzzzz", "scope": "knowledge"})
    assert response.json["references"] == [] and "No matching reference" in prompts[-1][0]
    monkeypatch.setattr("notes_app.services.ollama_generate", model)
    proposal = c.post("/api/ai/skill", json={"note_id": note["id"], "skill": "rewrite", "include_knowledge": True})
    assert proposal.status_code == 200 and proposal.json["kind"] == "content" and proposal.json["references"]
    assert c.get(f"/api/notes/{note['id']}").json["content"] == "UNRELATED_PRIVATE_CANARY"


def test_owner_gate_covers_knowledge_routes(tmp_path):
    from test_workspaces import config, HEADERS, URL
    from notes_app import create_app
    app = create_app(config(tmp_path))
    c = app.test_client()
    assert c.get("/api/v3/knowledge").status_code == 401
    assert c.post(URL, json={"confirm": True}, headers=HEADERS).status_code == 201
    assert c.get("/api/v3/knowledge", headers=HEADERS).status_code == 200
    assert c.get("/api/v3/knowledge/markdown-cheat-sheet/4", headers={**HEADERS, "X-UDA-User": "other@example.invalid"}).status_code == 403

