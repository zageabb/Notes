from __future__ import annotations

import os
from pathlib import Path

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix
from sqlalchemy.engine import make_url

from .access import install_access_control
from .models import db
from .services import ensure_runtime_dirs, migrate_database
from .workspaces import verify_private_workspace


def create_app(test_config: dict | None = None) -> Flask:
    root = Path(__file__).resolve().parent.parent
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder=str(root / "templates"),
        static_folder=str(root / "static"),
    )
    # Only trust UDA's single controlled proxy hop; isolate backend ingress.
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=1, x_host=1, x_prefix=1)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    database_path = Path(app.instance_path) / "notes.db"
    app.config.update(
        SECRET_KEY=os.getenv("NOTES_SECRET_KEY") or os.urandom(32),
        SQLALCHEMY_DATABASE_URI=os.getenv("NOTES_DATABASE_URI", f"sqlite:///{database_path}"),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        MAX_CONTENT_LENGTH=int(os.getenv("NOTES_MAX_UPLOAD_MB", "64")) * 1024 * 1024,
        UPLOAD_FOLDER=os.getenv("NOTES_UPLOAD_FOLDER", str(Path(app.instance_path) / "uploads")),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        NOTES_VERSION="2.0.1",
        NOTES_AUTH_MODE=os.getenv("NOTES_AUTH_MODE", "legacy"),
        NOTES_UDA_OWNER=os.getenv("NOTES_UDA_OWNER", ""),
        NOTES_UDA_ASSERTION=os.getenv("NOTES_UDA_ASSERTION", ""),
        NOTES_PUBLIC_ORIGIN=os.getenv("NOTES_PUBLIC_ORIGIN", ""),
        NOTES_SCRIPT_RUNNER_ENABLED=os.getenv("NOTES_SCRIPT_RUNNER_ENABLED","0"),
        NOTES_SCRIPT_RUNNER_IMAGE=os.getenv("NOTES_SCRIPT_RUNNER_IMAGE",""),
    )
    if test_config:
        app.config.update(test_config)

    database_url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    if database_url.get_backend_name() not in {"sqlite", "postgresql"}:
        raise ValueError("Notes supports SQLite and PostgreSQL only.")
    if database_url.get_backend_name() == "postgresql":
        # Explicit psycopg 3 dialect avoids the implicit psycopg2 default.
        if database_url.drivername != "postgresql+psycopg":
            raise ValueError("Use postgresql+psycopg:// with the optional PostgreSQL dependency profile.")
        app.config.setdefault("SQLALCHEMY_ENGINE_OPTIONS", {"pool_pre_ping": True})
    db.init_app(app)

    from .routes import bp
    app.register_blueprint(bp)
    install_access_control(app)

    with app.app_context():
        ensure_runtime_dirs()
        migrate_database()
        verify_private_workspace()

    return app
