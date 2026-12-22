"""Owner-only staged access changes, intentionally disconnected from authentication."""
from flask import g, current_app
from sqlalchemy import func

from .access import normalize_owner
from .models import WorkspaceAccessPlanEvent as Event, Workspace, db
from .sections import begin_structure_write

ROLES = frozenset({"admin", "editor", "reviewer", "viewer"})
MAX_PRINCIPALS = 100


class PlanError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def owner_workspace():
    wid = getattr(g, "notes_workspace_id", None)
    if (current_app.config["NOTES_AUTH_MODE"] != "uda-owner" or
            getattr(g, "notes_role", None) != "owner" or wid is None or
            getattr(g, "notes_principal", None) != normalize_owner(current_app.config["NOTES_UDA_OWNER"])):
        raise PlanError("A provisioned, verified owner workspace is required.", 403)
    workspace = db.session.get(Workspace, wid)
    if workspace is None:
        raise PlanError("Workspace unavailable.", 403)
    return workspace


def event_dict(event):
    return {"id": event.id, "principal": event.principal, "previous_role": event.previous_role,
            "role": event.role, "actor_id": event.actor_id, "created_at": event.created_at.isoformat() + "Z"}


def latest_entries(wid):
    latest = db.session.query(func.max(Event.id)).filter_by(workspace_id=wid).group_by(Event.principal)
    return Event.query.filter(Event.workspace_id == wid, Event.id.in_(latest)).order_by(Event.principal)


def plan_status():
    workspace = owner_workspace()
    events = Event.query.filter_by(workspace_id=workspace.id).order_by(Event.id.desc()).limit(50).all()
    return {"active_access": False, "entries": [event_dict(e) for e in latest_entries(workspace.id)],
            "recent_audit": [event_dict(e) for e in events]}


def change_plan(data):
    # Lock before every ORM read in this write transaction.
    begin_structure_write()
    workspace = owner_workspace()
    if not isinstance(data, dict) or data.get("confirm") is not True:
        raise PlanError("Explicit confirmation is required.")
    try:
        principal = normalize_owner(data.get("principal"))
    except ValueError:
        raise PlanError("Enter one valid email address.") from None
    if principal == g.notes_principal:
        raise PlanError("Owner access cannot be changed by this plan.")
    if "role" not in data:
        raise PlanError("Supply a planned role or null to withdraw.")
    role = data["role"]
    if role is not None and (not isinstance(role, str) or role not in ROLES):
        raise PlanError("Unsupported planned role.")
    expected = data.get("expected_event_id")
    if type(expected) is not int or not 0 <= expected <= 2**63 - 1:
        raise PlanError("Supply the latest event ID, or zero for a new entry.")
    prior = Event.query.filter_by(workspace_id=workspace.id, principal=principal).order_by(Event.id.desc()).first()
    if expected != (prior.id if prior else 0):
        raise PlanError("Access plan changed. Reload before making changes.", 409)
    previous = prior.role if prior else None
    if previous == role:
        return False
    if prior is None and latest_entries(workspace.id).count() >= MAX_PRINCIPALS:
        raise PlanError("This phase supports at most 100 distinct planned identities.")
    db.session.add(Event(workspace_id=workspace.id, actor_id=workspace.owner_id, principal=principal,
                         previous_role=previous, role=role))
    db.session.commit()
    return True
