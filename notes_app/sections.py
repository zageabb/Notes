"""Deterministic notebook section hierarchy operations."""
from datetime import datetime

from flask import jsonify
from sqlalchemy import text

from .acl import scoped_query, scoped_get
from .models import Note, Notebook, Section, db


class SectionError(ValueError):
    pass


def begin_structure_write():
    # Serialize structure validation and write transactions using DB-native locks.
    # A conservative single library lock is intentional until workspace ACLs land.
    if db.engine.dialect.name == "sqlite":
        db.session.execute(text("BEGIN IMMEDIATE"))
    elif db.engine.dialect.name == "postgresql":
        db.session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": 7834205310})
    else:
        raise RuntimeError("Unsupported Notes database backend.")


def identifier(value, label, nullable=False):
    if value is None and nullable:
        return None
    if type(value) is not int or not 0 < value <= 2**63 - 1:
        raise SectionError(f"Invalid {label}.")
    return value


def destination(notebook_id, section_id):
    notebook_id = identifier(notebook_id, "notebook")
    section_id = identifier(section_id, "section", nullable=True)
    notebook = scoped_get(Notebook, notebook_id)
    if not notebook:
        raise SectionError("Destination notebook is unavailable.")
    if section_id is not None:
        section = scoped_get(Section, section_id)
        if not section or section.notebook_id != notebook_id:
            raise SectionError("Destination section is not in this notebook.")
    return notebook_id, section_id


def section_dict(s):
    return dict(id=s.id, name=s.name, notebook_id=s.notebook_id, parent_id=s.parent_id, position=s.position)


def section_name(value):
    if not isinstance(value, str) or not value.strip() or len(value.strip()) > 120 or not value.strip().isprintable():
        raise SectionError("Enter a section name (1–120 printable characters).")
    return value.strip()


def descendants(section_id):
    """Iterative traversal; no fixed depth or recursive Python/SQL call stack."""
    rows = scoped_query(Section).with_entities(Section.id, Section.parent_id).all()
    children = {}
    for child, parent in rows:
        children.setdefault(parent, []).append(child)
    seen, todo = set(), [section_id]
    while todo:
        item = todo.pop()
        if item in seen:
            continue
        seen.add(item)
        todo.extend(children.get(item, []))
    return seen


def siblings(notebook_id, parent_id):
    return scoped_query(Section).filter_by(notebook_id=notebook_id, parent_id=parent_id).order_by(Section.position, Section.id).all()


def append_position(notebook_id, parent_id):
    return max((s.position for s in siblings(notebook_id, parent_id)), default=-1) + 1


def move_section(section, notebook_id, parent_id):
    notebook_id, parent_id = destination(notebook_id, parent_id)
    ids = descendants(section.id)
    if parent_id in ids:
        raise SectionError("A section cannot be moved into itself or a descendant.")
    if (notebook_id, parent_id) == (section.notebook_id, section.parent_id):
        return
    position = append_position(notebook_id, parent_id)
    # Also update trashed/archived documents; retain IDs, files and revision records.
    if notebook_id != section.notebook_id:
        scoped_query(Section).filter(Section.id.in_(ids)).update({Section.notebook_id: notebook_id}, synchronize_session="fetch")
    scoped_query(Note).filter(Note.section_id.in_(ids)).update(
        {Note.notebook_id: notebook_id, Note.updated_at: datetime.utcnow()}, synchronize_session="fetch")
    section.parent_id = parent_id
    section.position = position


def reorder_section(section, delta):
    if type(delta) is not int or delta not in (-1, 1):
        raise SectionError("Invalid section reorder direction.")
    rows = siblings(section.notebook_id, section.parent_id)
    index = rows.index(section)
    target = index + delta
    if 0 <= target < len(rows):
        rows[index], rows[target] = rows[target], rows[index]
        for i, row in enumerate(rows):
            row.position = i


def invalid(exc):
    db.session.rollback()
    return jsonify(error=str(exc)), 400
