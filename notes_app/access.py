"""Opt-in, fail-closed UDA owner boundary. Not a multiuser ACL implementation."""
from __future__ import annotations

import hmac
import ipaddress
import re
from urllib.parse import urlsplit

from flask import Flask, g, jsonify, request
from sqlalchemy import text

from .models import db
from .acl import permits


def normalize_owner(value: str) -> str:
    # UDA identities are email addresses. Reject ambiguous/multi-valued headers.
    if not isinstance(value, str) or len(value) > 254 or not re.fullmatch(
        r"[^\s@,;\x00-\x1f\x7f]+@[^\s@,;\x00-\x1f\x7f]+\.[^\s@,;\x00-\x1f\x7f]+", value
    ):
        raise ValueError("Configure one UDA owner email address.")
    return value.casefold()


def install_access_control(app: Flask) -> None:
    mode = app.config["NOTES_AUTH_MODE"]
    if mode == "legacy":
        @app.before_request
        def reject_provisioned_legacy():
            if request.endpoint == "notes.health" and request.method in {"GET", "HEAD"}:
                return None
            # Also fail closed if another same-version process has just provisioned
            # the library. Use an independent read so structural writers can acquire
            # their SQLite transaction before reading application data.
            with db.engine.connect() as conn:
                claimed = conn.execute(text(
                    "SELECT EXISTS(SELECT 1 FROM notes_workspace) OR "
                    "EXISTS(SELECT 1 FROM notes_account) OR "
                    "EXISTS(SELECT 1 FROM notes_workspace_membership)"
                )).scalar()
            if claimed:
                return jsonify(error="Provisioned Notes requires verified UDA owner access."), 403
            return None
        return
    if mode != "uda-owner":
        raise ValueError("Unknown NOTES_AUTH_MODE.")
    owner = normalize_owner(app.config["NOTES_UDA_OWNER"])
    assertion = app.config["NOTES_UDA_ASSERTION"]
    if not isinstance(assertion, str) or not re.fullmatch(r"[A-Za-z0-9_-]{32,256}", assertion):
        raise ValueError("Configure a strong URL-safe NOTES_UDA_ASSERTION.")
    origin = app.config["NOTES_PUBLIC_ORIGIN"]
    parts = urlsplit(origin)
    if (parts.scheme != "https" or not parts.hostname or parts.username or parts.password
            or parts.path or parts.query or parts.fragment
            or origin != f"https://{parts.netloc}" or "," in origin or any(c.isspace() for c in origin)):
        raise ValueError("Configure NOTES_PUBLIC_ORIGIN as the exact HTTPS origin.")
    # Validate an explicit port, if any.
    _ = parts.port

    @app.before_request
    def require_owner():
        # The only unauthenticated exception carries no document or identity data.
        if request.endpoint == "notes.health" and request.method in {"GET", "HEAD"}:
            return None
        try:
            local_peer = ipaddress.ip_address(request.remote_addr or "").is_loopback
        except ValueError:
            local_peer = False
        supplied = request.headers.get("X-Notes-Proxy-Assertion", "")
        if not local_peer or not hmac.compare_digest(supplied.encode("utf-8"), assertion.encode("ascii")):
            return jsonify(error="Authenticated Notes proxy required."), 401
        try:
            principal = normalize_owner(request.headers.get("X-UDA-User", ""))
        except ValueError:
            return jsonify(error="Authenticated Notes identity required."), 401
        if principal != owner:
            return jsonify(error="Notes access is restricted to the configured owner."), 403
        # A previous same-version process configured with a different owner must
        # not keep access after the actual owner adopts the library.
        with db.engine.connect() as conn:
            provisioned = conn.execute(text(
                "SELECT w.id AS workspace_id, w.owner_id, a.principal, m.role FROM notes_workspace w "
                "LEFT JOIN notes_account a ON w.owner_id=a.id "
                "LEFT JOIN notes_workspace_membership m ON m.workspace_id=w.id AND m.account_id=a.id"
            )).all()
        if provisioned and (len(provisioned) != 1 or provisioned[0].principal != principal or provisioned[0].role != "owner"):
            return jsonify(error="Workspace owner verification failed."), 403
        g.notes_principal = principal
        g.notes_workspace_id = provisioned[0].workspace_id if provisioned else None
        g.notes_role = "owner"
        if request.endpoint is not None and not permits(g.notes_role, request.endpoint):
            return jsonify(error="Notes endpoint is not authorized."), 403

        # Even a read-like model discovery call can contact a remote server.
        if request.method not in {"GET", "HEAD", "OPTIONS"} or request.endpoint == "notes.ai_models":
            supplied_origin = request.headers.get("Origin")
            fetch_site = request.headers.get("Sec-Fetch-Site")
            if (request.headers.get("X-Notes-Request") != "1"
                    or (supplied_origin is not None and supplied_origin != origin)
                    or (fetch_site is not None and fetch_site not in {"same-origin", "none"})):
                return jsonify(error="Cross-origin Notes request blocked."), 403
        return None

    @app.after_request
    def private_response(response):
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        # Legacy uploaded images may be active content; don't serve as executable pages.
        if request.endpoint == "static" and (request.view_args or {}).get("filename", "").startswith("images/"):
            response.headers["Content-Disposition"] = "attachment"
        return response
