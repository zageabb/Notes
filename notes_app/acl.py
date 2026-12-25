"""Explicit route capabilities and request-local workspace scope.

The owner gate remains mandatory. Roles below are policy groundwork, not an
invitation mechanism. Global settings, legacy assets and backup remain owner-only.
"""
from flask import g, has_request_context
from .models import Attachment, Note, Notebook, NoteRevision, Section, Tag, db, note_tags

ROLE_CAPABILITIES = {
    "owner": frozenset({"read", "edit", "organize", "purge", "ai", "owner"}),
    "admin": frozenset({"read", "edit", "organize", "ai"}),
    "editor": frozenset({"read", "edit", "ai"}),
    "reviewer": frozenset({"read"}),
    "viewer": frozenset({"read"}),
}

ROUTE_CAPABILITIES = {
    "read": "workspace_v3 navigation_v3 list_notebooks list_sections identity_v3 workspace_status get_note search attachment_file versions historical_versions historical_version comparison_candidates comparison_document markdown_preview export_note export_formatted_note export_manifest export_enhanced ai_skills knowledge_search knowledge_section dictionary_list dictionary_export ste_status ste_check service_worker",
    "edit": "create_note save_comparison_copy import_markdown_v3 update_note archive_note trash_note restore_note upload_attachment delete_attachment restore_version dictionary_create dictionary_update dictionary_delete dictionary_import",
    "organize": "create_section change_section delete_section delete_notebook rename_notebook create_notebook",
    "purge": "purge_note",
    "ai": "ai_chat ai_skill ai_rewrite_stream",
    "owner": "index server_comparison_draft workspace_bootstrap ai_settings_get ai_settings_save ai_models ai_test export_backup access_plan_get access_plan_change ste_import script_preview script_draft script_runner_status script_isolated_preview export_template_library document_template_library script_library_list script_library_detail script_library_create script_library_update script_library_recommend ai_plan_create ai_plan_list ai_plan_get ai_plan_file ai_plan_apply ai_plan_undo ai_plan_discard",
}
ENDPOINT_CAPABILITY = {
    f"notes.{name}": capability
    for capability, endpoints in ROUTE_CAPABILITIES.items()
    for name in endpoints.split()
}
ENDPOINT_CAPABILITY["static"] = "owner"  # includes legacy private uploads


def permits(role, endpoint):
    capability = ENDPOINT_CAPABILITY.get(endpoint)
    return capability in ROLE_CAPABILITIES.get(role, ())


def workspace_id():
    return getattr(g, "notes_workspace_id", None) if has_request_context() else None


def scoped_query(model):
    """Scope before filtering, pagination or ranking; avoid identity-map bypass."""
    query = model.query
    wid = workspace_id()
    if wid is None:
        # Legacy and authenticated pre-adoption owner retain existing behavior.
        return query
    notebooks = db.session.query(Notebook.id).filter(Notebook.workspace_id == wid)
    notes = db.session.query(Note.id).filter(Note.notebook_id.in_(notebooks))
    if model is Notebook:
        return query.filter(Notebook.workspace_id == wid)
    if model in (Note, Section):
        return query.filter(model.notebook_id.in_(notebooks))
    if model in (Attachment, NoteRevision):
        return query.filter(model.note_id.in_(notes))
    if model is Tag:
        return query.filter(Tag.id.in_(db.session.query(note_tags.c.tag_id).filter(note_tags.c.note_id.in_(notes))))
    raise ValueError("Model has no workspace scoping rule.")


def scoped_get(model, identifier):
    return scoped_query(model).filter(model.id == identifier).first()
