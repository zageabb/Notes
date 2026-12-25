"""Offline, read-only SQLite snapshot to a dedicated empty PostgreSQL schema."""
from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import os
import sqlite3
from datetime import datetime
from pathlib import Path

from sqlalchemy import BigInteger, Boolean, DateTime, Integer, String, create_engine, inspect, select, text
from sqlalchemy.engine import make_url

from .models import db
from .postgres_schema import SCHEMA_LOCK, create_schema_on_connection, validate_schema


class MigrationError(ValueError):
    pass


def typed_value(column, value):
    if value is None:
        if not column.nullable:
            raise MigrationError("NULL in a required source field.")
        return value
    if isinstance(column.type, Boolean):
        if type(value) is not int or value not in (0, 1):
            raise MigrationError("Invalid SQLite boolean value.")
        return bool(value)
    if isinstance(column.type, DateTime):
        try:
            dt = datetime.fromisoformat(value)
            if dt.tzinfo is not None:
                raise ValueError()
            return dt
        except (ValueError, TypeError):
            raise MigrationError("Invalid or timezone-aware source datetime.") from None
    if isinstance(column.type, Integer):
        if type(value) is not int or not -(2**63) <= value < 2**63:
            raise MigrationError("Invalid source integer value.")
        if not isinstance(column.type, BigInteger) and not -(2**31) <= value < 2**31:
            raise MigrationError("Source value exceeds destination integer range.")
        if column.primary_key and value <= 0:
            raise MigrationError("Source identifier must be positive.")
        return value
    if isinstance(column.type, String):
        if not isinstance(value, str) or "\x00" in value or (column.type.length and len(value) > column.type.length):
            raise MigrationError("Source text cannot be represented in the destination schema.")
        return value
    raise MigrationError("Unsupported source column type.")


def validate_snapshot(rows, uploads: Path):
    for table in db.metadata.sorted_tables:
        for fk in table.foreign_keys:
            parent = fk.column
            allowed = {r[parent.name] for r in rows[parent.table.name]}
            if any(r[fk.parent.name] is not None and r[fk.parent.name] not in allowed for r in rows[table.name]):
                raise MigrationError(f"Orphan foreign key in {table.name}. Repair a copy before migration.")
    notebooks = {r["id"]: r for r in rows["notebook"]}
    sections = {r["id"]: r for r in rows["section"]}
    if not any(r["name"] == "Inbox" for r in notebooks.values()):
        raise MigrationError("Expected current Notes schema and Inbox.")
    for note in rows["note"]:
        sid = note["section_id"]
        if note["notebook_id"] not in notebooks or (sid is not None and sections[sid]["notebook_id"] != note["notebook_id"]):
            raise MigrationError("Invalid document location.")
    # Parent-before-child ordering is required for PostgreSQL's self-reference FK.
    ordered, visited, visiting = [], set(), set()
    for id_ in sections:
        path, cursor = [], id_
        while cursor is not None and cursor not in visited:
            if cursor in visiting:
                raise MigrationError("Section cycle in source.")
            row = sections[cursor]
            parent = row["parent_id"]
            if parent is not None and sections[parent]["notebook_id"] != row["notebook_id"]:
                raise MigrationError("Invalid section parent notebook.")
            path.append(cursor)
            visiting.add(cursor)
            cursor = parent
        for item in reversed(path):
            ordered.append(sections[item])
            visited.add(item)
            visiting.remove(item)
    rows["section"] = ordered
    accounts, workspaces, members = [rows[n] for n in ("notes_account", "notes_workspace", "notes_workspace_membership")]
    if accounts or workspaces or members:
        if not (len(accounts) == len(workspaces) == len(members) == 1):
            raise MigrationError("Only the current single-owner workspace model is supported.")
        account, workspace, member = accounts[0], workspaces[0], members[0]
        if (workspace["owner_id"] != account["id"] or member["account_id"] != account["id"]
                or member["workspace_id"] != workspace["id"] or member["role"] != "owner"
                or any(n["workspace_id"] != workspace["id"] for n in notebooks.values())):
            raise MigrationError("Inconsistent private workspace ownership.")
    elif any(n["workspace_id"] is not None for n in notebooks.values()):
        raise MigrationError("Unresolved notebook ownership.")
    # Planned membership history is metadata only, not an authorization source.
    # Validate its owner, role transitions and canonical principal before copy.
    from .access import normalize_owner
    from .access_plan import ROLES
    planned = {}
    from .template_profiles import validate_library, valid_revision
    import json
    for row in rows["notes_export_template_library"]:
        try:
            if (not workspaces or row["workspace_id"] != workspaces[0]["id"] or row["owner_id"] != workspaces[0]["owner_id"]
                    or not row["revision"] or not valid_revision(row["revision"])):
                raise ValueError()
            validate_library(json.loads(row["payload_json"]))
        except (ValueError, TypeError, RecursionError):
            raise MigrationError("Invalid export template library or owner scope.") from None
    from .document_templates import validate_library as validate_document_templates
    for row in rows["notes_document_template_library"]:
        try:
            if (not workspaces or row["workspace_id"] != workspaces[0]["id"] or row["owner_id"] != workspaces[0]["owner_id"]
                    or not row["revision"] or not valid_revision(row["revision"])):
                raise ValueError()
            validate_document_templates(json.loads(row["payload_json"]))
        except (ValueError, TypeError, RecursionError):
            raise MigrationError("Invalid document template library or owner scope.") from None
    for event in sorted(rows["notes_workspace_access_plan_event"], key=lambda row: row["id"]):
        try:
            principal = normalize_owner(event["principal"])
        except ValueError:
            raise MigrationError("Invalid planned access identity.") from None
        if (not workspaces or event["workspace_id"] != workspaces[0]["id"]
                or event["actor_id"] != workspaces[0]["owner_id"]
                or principal != event["principal"] or principal == accounts[0]["principal"]
                or event["role"] not in ROLES | {None}
                or event["previous_role"] != planned.get(principal)
                or event["role"] == event["previous_role"]):
            raise MigrationError("Invalid planned access audit history.")
        planned[principal] = event["role"]
    from .dictionary import scope_key, validate_fields, DictionaryError
    import json
    wid = workspaces[0]["id"] if workspaces else None
    seen_terms = set()
    for entry in rows["notes_dictionary_entry"]:
        nid = entry["note_id"]
        try:
            validated = validate_fields({"term": entry["term"], "kind": entry["kind"],
                "part_of_speech": entry["part_of_speech"], "meaning": entry["meaning"], "forms": json.loads(entry["forms_json"]),
                "source": entry["source"], "approved": entry["state"] == "approved"})
        except (DictionaryError, ValueError, TypeError):
            raise MigrationError("Invalid custom dictionary entry.") from None
        key = (entry["scope_key"], entry["term_key"], entry["kind"], entry["part_of_speech"])
        if (entry["workspace_id"] != wid or entry["scope_key"] != scope_key(wid, nid) or key in seen_terms
                or entry["version"] < 1 or entry["state"] not in {"draft", "approved"} or any(entry[k] != v for k,v in validated.items())):
            raise MigrationError("Invalid custom dictionary scope or entry.")
        seen_terms.add(key)
    from .ste import validate_pack, FORMAT
    refs = rows["notes_ste_reference"]
    if len(refs) > 1:
        raise MigrationError("Multiple STE references in a single-owner snapshot.")
    for ref in refs:
        try:
            fields = validate_pack({"format":FORMAT,"issue":ref["issue"],"source":ref["source"],"entries":json.loads(ref["entries_json"])})
        except (ValueError, TypeError):
            raise MigrationError("Invalid STE reference.") from None
        if ref["workspace_id"] != wid or ref["scope_key"] != scope_key(wid,None) or ref["version"] < 1 or any(ref[k]!=v for k,v in fields.items()):
            raise MigrationError("Invalid STE reference scope or digest.")
    from .ai_operations import validate_plan_record
    for plan in rows["notes_ai_operation_plan"]:
        try:
            validate_plan_record(plan,wid)
        except (ValueError,TypeError,KeyError,AttributeError,RecursionError):
            raise MigrationError("Invalid AI operation plan record.") from None
    from .script_library import validate_snapshot as validate_scripts
    try:validate_scripts(rows,wid)
    except (ValueError,TypeError,KeyError):
        raise MigrationError("Invalid saved script catalogue.") from None
    hashes = {}
    for attachment in rows["attachment"]:
        name = attachment["stored_name"]
        path = uploads / name
        if name in {"", ".", ".."} or Path(name).name != name or "\\" in name or path.is_symlink() or not path.is_file():
            raise MigrationError("Missing or unsafe attachment path; use a complete verified snapshot.")
        if path.stat().st_size != attachment["size_bytes"]:
            raise MigrationError("Attachment size mismatch.")
        with path.open("rb") as stream:
            hasher = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                hasher.update(chunk)
            digest = hasher.hexdigest()
        hashes[attachment["id"]] = digest
    return hashes


def read_snapshot(source: Path, uploads: Path):
    if not source.is_file() or not uploads.is_dir():
        raise MigrationError("Provide a SQLite backup and its matching attachment directory.")
    with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise MigrationError("SQLite integrity check failed.")
        rows = {}
        for table in db.metadata.sorted_tables:
            expected = {c.name for c in table.columns}
            existing = {r["name"] for r in conn.execute(f'PRAGMA table_info("{table.name}")')}
            if existing != expected:
                raise MigrationError(f"Unexpected source schema for {table.name}; migrate a backup copy to the current Notes version first.")
            rows[table.name] = [{c.name: typed_value(c, r[c.name]) for c in table.columns}
                                for r in conn.execute(f'SELECT * FROM "{table.name}"')]
    hashes = validate_snapshot(rows, uploads)
    return rows, hashes


def copy_to_postgres(rows, target_uri):
    url = make_url(target_uri)
    if url.drivername != "postgresql+psycopg":
        raise MigrationError("Target must use postgresql+psycopg.")
    engine = create_engine(url, hide_parameters=True)
    try:
        with engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": SCHEMA_LOCK})
            inspection = inspect(conn)
            if inspection.get_table_names() or inspection.get_view_names() or inspection.get_sequence_names():
                raise MigrationError("Target schema must be empty. Existing data will never be overwritten.")
            create_schema_on_connection(conn)
            for table in db.metadata.sorted_tables:
                items = rows[table.name]
                if items:
                    # Preserve explicit primary keys. Insert self-referencing sections in parent order.
                    if table.name == "section":
                        for row in items:
                            conn.execute(table.insert(), row)
                    else:
                        conn.execute(table.insert(), items)
                if "id" in table.c and items and isinstance(table.c.id.type,Integer):
                    seq = conn.execute(text("SELECT pg_get_serial_sequence(:table, 'id')"), {"table": table.name}).scalar()
                    if not seq:
                        raise MigrationError("Destination identity sequence unavailable.")
                    conn.execute(text("SELECT setval(CAST(:seq AS regclass), :last, true)"),
                                 {"seq": seq, "last": max(r["id"] for r in items)})
            # Compare every value, not just counts; failure rolls back the schema and data.
            for table in db.metadata.sorted_tables:
                key = tuple(c.name for c in table.primary_key)
                sort_key = lambda r: tuple(r[k] for k in key)
                actual = [dict(r) for r in conn.execute(select(table)).mappings()]
                if sorted(actual, key=sort_key) != sorted(rows[table.name], key=sort_key):
                    raise MigrationError(f"PostgreSQL verification mismatch in {table.name}.")
            validate_schema(conn)
    finally:
        engine.dispose()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True, help="Verified offline SQLite backup")
    parser.add_argument("--uploads", type=Path, required=True, help="Matching backup upload directory")
    parser.add_argument("--apply", action="store_true", help="Explicitly copy into an empty target schema")
    args = parser.parse_args()
    try:
        rows, hashes = read_snapshot(args.source, args.uploads)
        print("Validated source table counts:", ", ".join(f"{k}={len(v)}" for k, v in rows.items()))
        print(f"Verified {len(hashes)} attachment sizes and SHA-256 reads.")
        if not args.apply:
            print("DRY RUN: no destination accessed and no writes made.")
            return 0
        uri = os.environ.get("NOTES_MIGRATION_TARGET_URI")
        if not uri:
            raise MigrationError("Set NOTES_MIGRATION_TARGET_URI to a dedicated empty PostgreSQL database.")
        copy_to_postgres(rows, uri)
        print("PostgreSQL copy committed; all copied rows verified. Source and attachment files unchanged.")
        return 0
    except MigrationError as exc:
        print("Migration blocked:", exc)
    except Exception:
        # Database/driver diagnostics can contain connection strings or private data.
        print("Migration failed; no confirmed successful copy. Inspect securely in an isolated environment.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())

