from __future__ import annotations

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy


db = SQLAlchemy()

# SQLite INTEGER PRIMARY KEY retains its original rowid/autoincrement behaviour;
# PostgreSQL BIGINT preserves the full range of existing SQLite identifiers.
id_type = db.BigInteger().with_variant(db.Integer(), 'sqlite')

note_tags = db.Table(
    "note_tags",
    db.Column("note_id", id_type, db.ForeignKey("note.id", ondelete="CASCADE"), primary_key=True),
    db.Column("tag_id", id_type, db.ForeignKey("tag.id", ondelete="CASCADE"), primary_key=True),
)


class Account(db.Model):
    """Stable local identifier for a verified UDA identity, never a password store."""
    __tablename__ = "notes_account"
    id = db.Column(id_type, primary_key=True)
    principal = db.Column(db.String(254), nullable=False, unique=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Workspace(db.Model):
    __tablename__ = "notes_workspace"
    id = db.Column(id_type, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    owner_id = db.Column(id_type, db.ForeignKey("notes_account.id"), nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class WorkspaceMembership(db.Model):
    __tablename__ = "notes_workspace_membership"
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), primary_key=True)
    account_id = db.Column(id_type, db.ForeignKey("notes_account.id"), primary_key=True)
    role = db.Column(db.String(16), nullable=False)
    __table_args__ = (db.CheckConstraint("role IN ('owner','admin','editor','reviewer','viewer')", name="workspace_membership_role"),)


class WorkspaceAccessPlanEvent(db.Model):
    """Owner-approved future roster change; never an active membership."""
    __tablename__ = "notes_workspace_access_plan_event"
    id = db.Column(id_type, primary_key=True)
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), nullable=False, index=True)
    actor_id = db.Column(id_type, db.ForeignKey("notes_account.id"), nullable=False)
    principal = db.Column(db.String(254), nullable=False)
    previous_role = db.Column(db.String(16), nullable=True)
    role = db.Column(db.String(16), nullable=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        db.CheckConstraint("role IS NULL OR role IN ('admin','editor','reviewer','viewer')", name="access_plan_role"),
        db.CheckConstraint("previous_role IS NULL OR previous_role IN ('admin','editor','reviewer','viewer')", name="access_plan_previous_role"),
        db.Index("ix_access_plan_principal", "workspace_id", "principal", "id"),
        {"sqlite_autoincrement": True},
    )


class Notebook(db.Model):
    __tablename__ = "notebook"
    id = db.Column(id_type, primary_key=True)
    name = db.Column(db.String(120), nullable=False, unique=True)
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class Section(db.Model):
    __tablename__ = "section"
    id = db.Column(id_type, primary_key=True)
    notebook_id = db.Column(id_type, db.ForeignKey("notebook.id"), nullable=False, index=True)
    parent_id = db.Column(id_type, db.ForeignKey("section.id"), nullable=True, index=True)
    name = db.Column(db.String(120), nullable=False)
    position = db.Column(db.Integer, nullable=False, default=0)
    __table_args__ = {"sqlite_autoincrement": True}


class Tag(db.Model):
    __tablename__ = "tag"
    id = db.Column(id_type, primary_key=True)
    name = db.Column(db.String(80), nullable=False, unique=True, index=True)


class Note(db.Model):
    __tablename__ = "note"
    id = db.Column(id_type, primary_key=True)
    title = db.Column(db.String(200), nullable=False, default="Untitled")
    content = db.Column(db.Text, nullable=False, default="")
    image = db.Column(db.String(200))  # legacy v1 image field retained for compatibility
    notebook_id = db.Column(id_type, db.ForeignKey("notebook.id"), nullable=True, index=True)
    section_id = db.Column(id_type, db.ForeignKey("section.id"), nullable=True, index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, onupdate=datetime.utcnow)
    pinned = db.Column(db.Boolean, nullable=False, default=False)
    favourite = db.Column(db.Boolean, nullable=False, default=False)
    archived = db.Column(db.Boolean, nullable=False, default=False)
    source_url = db.Column(db.String(1000), nullable=True)
    deleted_at = db.Column(db.DateTime, nullable=True, index=True)
    metadata_json = db.Column(db.Text, nullable=False, default="{}")

    notebook = db.relationship("Notebook", backref=db.backref("notes", lazy=True))
    tags = db.relationship("Tag", secondary=note_tags, lazy="selectin", backref=db.backref("notes", lazy="dynamic"))
    attachments = db.relationship("Attachment", backref="note", lazy="selectin", cascade="all, delete-orphan")


class Attachment(db.Model):
    __tablename__ = "attachment"
    id = db.Column(id_type, primary_key=True)
    note_id = db.Column(id_type, db.ForeignKey("note.id", ondelete="CASCADE"), nullable=False, index=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False, unique=True)
    mime_type = db.Column(db.String(160), nullable=True)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    extracted_text = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class NoteRevision(db.Model):
    __tablename__ = "note_revision"
    id = db.Column(id_type, primary_key=True)
    note_id = db.Column(id_type, db.ForeignKey("note.id", ondelete="CASCADE"), nullable=False, index=True)
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text, nullable=False)
    notebook_id = db.Column(id_type, nullable=True)
    section_id = db.Column(id_type, nullable=True)
    tags_csv = db.Column(db.Text, nullable=False, default="")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow, index=True)

    note = db.relationship("Note", backref=db.backref("revisions", lazy="dynamic", cascade="all, delete-orphan"))


class DictionaryEntry(db.Model):
    """Locally curated terminology, separate from any licensed STE dictionary."""
    __tablename__ = "notes_dictionary_entry"
    id = db.Column(id_type, primary_key=True)
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), nullable=True, index=True)
    note_id = db.Column(id_type, db.ForeignKey("note.id", ondelete="CASCADE"), nullable=True, index=True)
    scope_key = db.Column(db.String(64), nullable=False)
    term = db.Column(db.String(120), nullable=False)
    term_key = db.Column(db.String(240), nullable=False)
    kind = db.Column(db.String(16), nullable=False)
    part_of_speech = db.Column(db.String(20), nullable=False)
    meaning = db.Column(db.String(1000), nullable=False)
    forms_json = db.Column(db.Text, nullable=False, default="[]")
    source = db.Column(db.String(500), nullable=False, default="")
    state = db.Column(db.String(12), nullable=False, default="draft")
    version = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        db.UniqueConstraint("scope_key", "term_key", "kind", "part_of_speech", name="dictionary_unique_term"),
        db.CheckConstraint("kind IN ('term','abbreviation')", name="dictionary_kind"),
        db.CheckConstraint("state IN ('draft','approved')", name="dictionary_state"),
        db.CheckConstraint("version >= 1", name="dictionary_version"),
        {"sqlite_autoincrement": True},
    )


class SteReference(db.Model):
    """Private, user-imported reference; never shipped with Notes."""
    __tablename__ = "notes_ste_reference"
    id = db.Column(id_type, primary_key=True)
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), nullable=True)
    scope_key = db.Column(db.String(64), nullable=False, unique=True)
    issue = db.Column(db.String(120), nullable=False)
    source = db.Column(db.String(500), nullable=False)
    digest = db.Column(db.String(64), nullable=False)
    entries_json = db.Column(db.Text, nullable=False)
    version = db.Column(db.Integer, nullable=False, default=1)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (db.CheckConstraint("version >= 1", name="ste_reference_version"), {"sqlite_autoincrement": True})


class AiOperationPlan(db.Model):
    """Private, expiring and single-use document operation proposal."""
    __tablename__ = "notes_ai_operation_plan"
    id = db.Column(db.String(32), primary_key=True)
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), nullable=True, index=True)
    digest = db.Column(db.String(64), nullable=False)
    status = db.Column(db.String(12), nullable=False)
    payload_json = db.Column(db.Text, nullable=False)
    result_json = db.Column(db.Text, nullable=False, default="[]")
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    expires_at = db.Column(db.DateTime, nullable=False)
    resolved_at = db.Column(db.DateTime, nullable=True)
    __table_args__ = (db.CheckConstraint("status IN ('pending','applied','discarded','expired')", name="ai_operation_plan_status"),)


class SavedScript(db.Model):
    """Private script identity; version rows are append-only."""
    __tablename__ = "notes_saved_script"
    id = db.Column(id_type, primary_key=True)
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), nullable=True, index=True)
    current_version = db.Column(db.Integer, nullable=False, default=1)
    __table_args__ = (db.CheckConstraint("current_version >= 1", name="saved_script_version"), {"sqlite_autoincrement": True})


class SavedScriptVersion(db.Model):
    __tablename__ = "notes_saved_script_version"
    id = db.Column(id_type, primary_key=True)
    script_id = db.Column(id_type, db.ForeignKey("notes_saved_script.id", ondelete="CASCADE"), nullable=False, index=True)
    version = db.Column(db.Integer, nullable=False)
    name = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(80), nullable=False)
    description = db.Column(db.String(1000), nullable=False)
    runtime = db.Column(db.String(12), nullable=False)
    source = db.Column(db.Text, nullable=False)
    digest = db.Column(db.String(64), nullable=False)
    assistant_visible = db.Column(db.Boolean, nullable=False, default=False)
    archived = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
    __table_args__ = (
        db.UniqueConstraint("script_id","version",name="saved_script_unique_version"),
        db.CheckConstraint("version >= 1",name="saved_script_positive_version"),
        db.CheckConstraint("runtime IN ('bounded','isolated')",name="saved_script_runtime"),
        {"sqlite_autoincrement": True},
    )


class ExportTemplateLibrary(db.Model):
    """One bounded, explicitly managed template snapshot per private workspace."""
    __tablename__ = "notes_export_template_library"
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), primary_key=True)
    owner_id = db.Column(id_type, db.ForeignKey("notes_account.id"), nullable=False)
    revision = db.Column(db.String(32), nullable=False)
    payload_json = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)


class DocumentTemplateLibrary(db.Model):
    """Separate Markdown content library, not export formatting profiles."""
    __tablename__ = "notes_document_template_library"
    workspace_id = db.Column(id_type, db.ForeignKey("notes_workspace.id"), primary_key=True)
    owner_id = db.Column(id_type, db.ForeignKey("notes_account.id"), nullable=False)
    revision = db.Column(db.String(32), nullable=False)
    payload_json = db.Column(db.Text, nullable=False)
    updated_at = db.Column(db.DateTime, nullable=False, default=datetime.utcnow)
