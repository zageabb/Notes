"""Curated, scoped vocabulary. This is NOT the ASD-STE100 normative word list."""
from __future__ import annotations

from datetime import datetime
import json
import unicodedata

from sqlalchemy import or_

from .acl import scoped_get, scoped_query, workspace_id
from .models import DictionaryEntry as Entry, Note, Workspace, db
from .sections import begin_structure_write

KINDS = {"term", "abbreviation"}
PARTS = {"unspecified", "noun", "verb", "adjective", "adverb", "other"}
MAX_ENTRIES = 5000
MAX_BATCH = 250
FIELDS = {"term", "kind", "part_of_speech", "meaning", "forms", "source", "approved"}


class DictionaryError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def term_key(value):
    return unicodedata.normalize("NFKC", value).casefold()


def scope_key(wid, nid):
    return f"note:{nid}" if nid is not None else f"library:{wid if wid is not None else 'legacy'}"


def clean_text(value, label, limit, required=True):
    if not isinstance(value, str) or len(value) > limit or any(unicodedata.category(c).startswith("C") for c in value):
        raise DictionaryError(f"Invalid {label} (maximum {limit} characters; no control characters).")
    value = " ".join(value.split())
    if required and not value:
        raise DictionaryError(f"{label} is required.")
    return value


def validate_fields(data):
    if not isinstance(data, dict) or set(data) != FIELDS:
        raise DictionaryError("Supply the term, kind, part of speech, meaning/expansion, forms, source and approval state.")
    term = clean_text(data["term"], "Term", 120)
    key = term_key(term)
    if len(key) > 240 or not any(c.isalnum() for c in key):
        raise DictionaryError("Term must contain a letter or number.")
    kind = data["kind"]
    pos = data["part_of_speech"]
    if not isinstance(kind, str) or kind not in KINDS or not isinstance(pos, str) or pos not in PARTS:
        raise DictionaryError("Unsupported terminology type or part of speech.")
    if type(data["approved"]) is not bool:
        raise DictionaryError("Explicit approval state is required.")
    forms = data["forms"]
    if not isinstance(forms, list) or len(forms) > 20:
        raise DictionaryError("Supply at most 20 alternative forms.")
    cleaned = [clean_text(f, "Alternative form", 120) for f in forms]
    form_keys = [term_key(f) for f in cleaned]
    if key in form_keys or len(set(form_keys)) != len(form_keys) or any(not any(c.isalnum() for c in k) for k in form_keys):
        raise DictionaryError("Alternative forms must be distinct from the term and each other.")
    return dict(term=term, term_key=key, kind=kind, part_of_speech=pos,
                meaning=clean_text(data["meaning"], "Meaning or expansion", 1000),
                forms_json=json.dumps(cleaned, ensure_ascii=False),
                source=clean_text(data["source"], "Source", 500, False),
                state="approved" if data["approved"] else "draft")


def visible_entries():
    # Even within the adopted workspace, document-scoped entries must never
    # leak from an orphan/unassigned/not-visible note.
    notes = scoped_query(Note).with_entities(Note.id)
    return Entry.query.filter(Entry.workspace_id == workspace_id(),
                              or_(Entry.note_id.is_(None), Entry.note_id.in_(notes)))


def validate_scope(nid, writing=False):
    if nid is not None:
        if type(nid) is not int or not 0 < nid <= 2**63-1:
            raise DictionaryError("Invalid document ID.")
        note = scoped_get(Note, nid)
        if not note:
            raise DictionaryError("Document unavailable.", 404)
        if writing and note.deleted_at is not None:
            raise DictionaryError("Restore the document from Trash before editing its dictionary.", 409)
    return nid


def entry_dict(e):
    return {"id": e.id, "note_id": e.note_id, "term": e.term, "kind": e.kind, "part_of_speech": e.part_of_speech,
            "meaning": e.meaning, "forms": json.loads(e.forms_json), "source": e.source,
            "approved": e.state == "approved", "version": e.version,
            "created_at": e.created_at.isoformat(), "updated_at": e.updated_at.isoformat()}


def scoped_entries(nid):
    validate_scope(nid)
    return visible_entries().filter(Entry.note_id == nid)


def list_entries(nid, q="", after=0):
    if len(q) > 120 or type(after) is not int or after < 0:
        raise DictionaryError("Invalid dictionary search.")
    query = scoped_entries(nid)
    if q.strip():
        query = query.filter(or_(Entry.term_key.contains(term_key(q.strip()), autoescape=True),
                                 Entry.meaning.icontains(q.strip(), autoescape=True), Entry.forms_json.icontains(q.strip(), autoescape=True)))
    entries = query.filter(Entry.id > after).order_by(Entry.id).limit(101).all()
    return {"entries": [entry_dict(e) for e in entries[:100]], "next_after": entries[99].id if len(entries)>100 else None}


def begin_dictionary_write():
    begin_structure_write()
    # Recheck ownership under the same structure lock: adoption could have
    # completed after the request's identity check.
    workspace = Workspace.query.first()
    if (workspace.id if workspace else None) != workspace_id():
        raise DictionaryError("Workspace changed. Reload before modifying the dictionary.", 409)


def create_entries(nid, rows, *, imported=False):
    begin_dictionary_write()
    validate_scope(nid, writing=True)
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_BATCH:
        raise DictionaryError("Supply 1–250 dictionary entries.")
    wid = workspace_id()
    key = scope_key(wid, nid)
    validated = []
    existing = {(e.term_key, e.kind, e.part_of_speech) for e in scoped_entries(nid)}
    if visible_entries().count() + len(rows) > MAX_ENTRIES:
        raise DictionaryError("Dictionary has reached the 5000-entry workspace limit.")
    for row in rows:
        fields = validate_fields(row)
        unique = (fields["term_key"], fields["kind"], fields["part_of_speech"])
        if unique in existing:
            raise DictionaryError("Duplicate term/type/part of speech in this dictionary; update it explicitly instead.", 409)
        existing.add(unique)
        if imported:
            fields["state"] = "draft"  # imported terminology must be personally reviewed
        validated.append(fields)
    entries = [Entry(workspace_id=wid, note_id=nid, scope_key=key, **fields) for fields in validated]
    db.session.add_all(entries)
    db.session.commit()
    return [entry_dict(e) for e in entries]


def update_entry(eid, data):
    begin_dictionary_write()
    if not isinstance(data, dict) or set(data) != FIELDS | {"expected_version"}:
        raise DictionaryError("Supply complete entry and expected version.")
    e = visible_entries().filter_by(id=eid).first()
    if not e:
        raise DictionaryError("Dictionary entry unavailable.", 404)
    validate_scope(e.note_id, writing=True)
    if type(data["expected_version"]) is not int or e.version != data["expected_version"]:
        raise DictionaryError("Dictionary entry changed. Reload and try again.", 409)
    fields = validate_fields({k:v for k,v in data.items() if k != "expected_version"})
    if scoped_entries(e.note_id).filter(Entry.id != eid, Entry.term_key == fields["term_key"], Entry.kind == fields["kind"], Entry.part_of_speech == fields["part_of_speech"]).first():
        raise DictionaryError("Duplicate term/type/part of speech in this dictionary.", 409)
    for name, value in fields.items():
        setattr(e, name, value)
    e.version += 1
    e.updated_at = datetime.utcnow()
    db.session.commit()
    return entry_dict(e)


def delete_entry(eid, data):
    begin_dictionary_write()
    if not isinstance(data, dict) or set(data) != {"expected_version", "confirm"} or data["confirm"] is not True:
        raise DictionaryError("Explicit confirmation is required.")
    e = visible_entries().filter_by(id=eid).first()
    if not e:
        raise DictionaryError("Dictionary entry unavailable.", 404)
    validate_scope(e.note_id, writing=True)
    if type(data["expected_version"]) is not int or e.version != data["expected_version"]:
        raise DictionaryError("Dictionary entry changed. Reload and try again.", 409)
    db.session.delete(e)
    db.session.commit()


def portable_entries(nid):
    return {"format": "notes-custom-dictionary-v1", "entries": [
        {k: v for k,v in entry_dict(e).items() if k in FIELDS}
        for e in scoped_entries(nid).order_by(Entry.id)
    ]}


def has_phrase(text, name):
    """Simple Unicode word-boundary lookup, not a grammatical STE judgement."""
    index = text.find(name)
    def word(c): return c.isalnum() or c == "_"
    while index >= 0:
        end = index + len(name)
        if (index == 0 or not word(text[index-1])) and (end == len(text) or not word(text[end])):
            return True
        index = text.find(name, index+1)
    return False


def dictionary_context(note, question):
    """Return pertinent explicitly approved entries only. Never normative STE."""
    nid = note.id if note is not None else None
    text = " ".join(term_key((question or "")[:4000] + "\n" + ((note.title + "\n" + note.content[:18000]) if note else "")).split())
    query = visible_entries().filter(Entry.state == "approved", or_(Entry.note_id.is_(None), Entry.note_id == nid))
    from functools import lru_cache
    @lru_cache(maxsize=MAX_ENTRIES*21)
    def hit(name):
        return has_phrase(text, name)
    selected, matching_keys = {}, set()
    for e in query.order_by(Entry.id).limit(MAX_ENTRIES):
        key = (e.term_key, e.kind, e.part_of_speech)
        if key not in selected or e.note_id is not None:
            selected[key] = e
        forms = json.loads(e.forms_json)
        if any(hit(name) for name in [e.term_key] + [term_key(f) for f in forms]):
            matching_keys.add(key)
    # Document approval overrides library meaning, including when the matching
    # alternative spelling was on the library entry. Drafts never shadow it.
    matches = sorted((selected[k] for k in matching_keys), key=lambda e: (e.note_id is None, e.id))
    refs, lines = [], []
    for e in matches:
        ref = {"id": e.id, "version": e.version, "term": e.term, "scope": "document" if e.note_id is not None else "library"}
        line = json.dumps({**ref, "kind": e.kind, "part_of_speech": e.part_of_speech, "meaning": e.meaning,
                           "forms": json.loads(e.forms_json), "source": e.source}, ensure_ascii=False)
        if len(refs)>=20 or sum(len(x)+1 for x in lines)+len(line)>10000:
            break
        refs.append(ref)
        lines.append(line)
    return "\n".join(lines), refs
