"""Phase 2B.1: one private owner workspace, with no member invitation/access yet."""
from flask import current_app, g

from .access import normalize_owner
from .models import Account, DictionaryEntry, SteReference, AiOperationPlan, SavedScript, ExportTemplateLibrary, DocumentTemplateLibrary, Note, Notebook, Section, Workspace, WorkspaceMembership, db
from .sections import begin_structure_write


class WorkspaceError(ValueError):
    pass


def validate_hierarchy(workspace_id=None):
    """Reject orphans and inconsistent section ownership before formal adoption."""
    notebooks = {n.id: n.workspace_id for n in Notebook.query.all()}
    if not Notebook.query.filter_by(name="Inbox").first():
        raise WorkspaceError("Private workspace requires the existing Inbox.")
    if any(value != workspace_id for value in notebooks.values()):
        raise WorkspaceError("Notebook ownership is inconsistent. Inspect a recovered copy before continuing.")
    sections = {s.id: (s.notebook_id, s.parent_id) for s in Section.query.all()}
    for notebook_id, parent_id in sections.values():
        if notebook_id not in notebooks or (parent_id is not None and (parent_id not in sections or sections[parent_id][0] != notebook_id)):
            raise WorkspaceError("Invalid section ownership. Repair on an isolated copy.")
    # Validate all parent chains in linear time, without depth cap.
    checked = set()
    for section_id in sections:
        path = set()
        current = section_id
        while current is not None and current not in checked:
            if current in path:
                raise WorkspaceError("A section cycle must be repaired before workspace adoption.")
            path.add(current)
            current = sections[current][1]
        checked.update(path)
    for notebook_id, section_id in db.session.query(Note.notebook_id, Note.section_id):
        if notebook_id not in notebooks or (section_id is not None and (section_id not in sections or sections[section_id][0] != notebook_id)):
            raise WorkspaceError("Invalid document location. Repair on an isolated copy.")


def verify_private_workspace():
    """Never weaken existing ownership or allow a second account by configuration."""
    workspaces = Workspace.query.all()
    accounts = Account.query.all()
    memberships = WorkspaceMembership.query.all()
    if not workspaces and not accounts and not memberships:
        if Notebook.query.filter(Notebook.workspace_id.isnot(None)).first() or SavedScript.query.filter(SavedScript.workspace_id.isnot(None)).first() or ExportTemplateLibrary.query.first() or DocumentTemplateLibrary.query.first():
            raise WorkspaceError("Unresolved workspace ownership. Restore a consistent backup.")
        return None
    if current_app.config["NOTES_AUTH_MODE"] != "uda-owner":
        raise WorkspaceError("A provisioned library requires UDA owner mode; legacy access is disabled.")
    if len(workspaces) != 1 or len(accounts) != 1 or len(memberships) != 1:
        raise WorkspaceError("Multiple or incomplete workspace identities are not supported by this phase.")
    workspace, account, member = workspaces[0], accounts[0], memberships[0]
    if (workspace.owner_id != account.id or member.account_id != account.id or member.workspace_id != workspace.id
            or member.role != "owner" or account.principal != normalize_owner(current_app.config["NOTES_UDA_OWNER"])):
        raise WorkspaceError("Configured owner does not match the provisioned workspace.")
    validate_hierarchy(workspace.id)
    if SavedScript.query.filter((SavedScript.workspace_id.is_(None)) | (SavedScript.workspace_id != workspace.id)).first():
        raise WorkspaceError("Saved script ownership is inconsistent. Restore a consistent backup.")
    if ExportTemplateLibrary.query.filter((ExportTemplateLibrary.workspace_id != workspace.id) | (ExportTemplateLibrary.owner_id != account.id)).first():
        raise WorkspaceError("Export template ownership is inconsistent. Restore a consistent backup.")
    if DocumentTemplateLibrary.query.filter((DocumentTemplateLibrary.workspace_id != workspace.id) | (DocumentTemplateLibrary.owner_id != account.id)).first():
        raise WorkspaceError("Document template ownership is inconsistent. Restore a consistent backup.")
    return workspace


def bootstrap_private_workspace():
    # Must be called only from a CSRF-protected, authenticated owner request.
    if current_app.config["NOTES_AUTH_MODE"] != "uda-owner" or getattr(g, "notes_principal", None) != normalize_owner(current_app.config["NOTES_UDA_OWNER"]):
        raise WorkspaceError("Verified UDA owner required.")
    begin_structure_write()
    existing = verify_private_workspace()
    if existing is not None:
        return existing, False
    validate_hierarchy()
    account = Account(principal=g.notes_principal)
    db.session.add(account)
    db.session.flush()
    workspace = Workspace(name="My private workspace", owner_id=account.id)
    db.session.add(workspace)
    db.session.flush()
    db.session.add(WorkspaceMembership(workspace_id=workspace.id, account_id=account.id, role="owner"))
    Notebook.query.update({Notebook.workspace_id: workspace.id}, synchronize_session=False)
    # Legacy dictionaries become part of the explicitly adopted private library.
    from .dictionary import scope_key
    note_ids = {row[0] for row in db.session.query(Note.id)}
    if any(e.workspace_id is not None or e.scope_key != scope_key(None, e.note_id)
           or (e.note_id is not None and e.note_id not in note_ids) for e in DictionaryEntry.query):
        raise WorkspaceError("Dictionary ownership is inconsistent. Inspect a recovered copy.")
    DictionaryEntry.query.filter_by(note_id=None).update(
        {DictionaryEntry.workspace_id: workspace.id, DictionaryEntry.scope_key: f"library:{workspace.id}"}, synchronize_session=False)
    DictionaryEntry.query.filter(DictionaryEntry.note_id.isnot(None)).update(
        {DictionaryEntry.workspace_id: workspace.id}, synchronize_session=False)
    if any(r.workspace_id is not None or r.scope_key != scope_key(None,None) for r in SteReference.query):
        raise WorkspaceError("STE reference ownership is inconsistent.")
    SteReference.query.update({SteReference.workspace_id: workspace.id, SteReference.scope_key: scope_key(workspace.id,None)}, synchronize_session=False)
    from .ai_operations import close
    for plan in AiOperationPlan.query:
        if plan.workspace_id is not None:
            raise WorkspaceError("AI operation plan ownership is inconsistent.")
        if plan.status=="pending":
            close(plan,"discarded")
        plan.workspace_id=workspace.id
    if SavedScript.query.filter(SavedScript.workspace_id.isnot(None)).first():
        raise WorkspaceError("Script library ownership is inconsistent.")
    SavedScript.query.update({SavedScript.workspace_id: workspace.id}, synchronize_session=False)
    db.session.commit()
    return workspace, True


def private_workspace_status():
    if current_app.config["NOTES_AUTH_MODE"] != "uda-owner":
        return {"available": False, "provisioned": False, "multiuser": False}
    workspace = Workspace.query.first()
    if workspace is None:
        return {"available": True, "provisioned": False, "multiuser": False}
    return {"available": True, "provisioned": True, "multiuser": False,
            "workspace": {"id": workspace.id, "name": workspace.name, "role": "owner"}}


def private_workspace_id():
    workspace = Workspace.query.first()
    return workspace.id if workspace else None
