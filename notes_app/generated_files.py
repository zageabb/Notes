"""Validate and promote isolated script files. Never parse binary file formats."""
import base64
import binascii
import hashlib
import os
import re
import stat
from pathlib import Path

from flask import current_app
from .acl import scoped_get
from .models import Attachment, Note, db
from .ai_operations import OperationError

MAX_FILES = 4
MAX_FILE_BYTES = 128 * 1024
MAX_TOTAL_BYTES = 256 * 1024
TEXT_EXT = {".txt", ".md", ".csv", ".json", ".log"}
BINARY_EXT = {".pdf", ".docx", ".xlsx", ".pptx", ".png", ".jpg", ".jpeg", ".webp"}
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9 _.-]{0,118}\.[A-Za-z0-9]{1,5}\Z")


def is_file_batch(ops):
    return isinstance(ops, list) and any(isinstance(o, dict) and o.get("action") == "attach" for o in ops)


def validate(ops, snapshot, *, normalized=False):
    if not isinstance(ops, list) or not 1 <= len(ops) <= MAX_FILES:
        raise OperationError("Choose one to four generated files.")
    result, total, names = [], 0, set()
    for op in ops:
        keys = {"action", "note_id", "filename", "data_base64"}
        if normalized:
            keys |= {"size_bytes", "sha256"}
        if not isinstance(op, dict) or set(op) != keys or op["action"] != "attach":
            raise OperationError("File plans must contain only attachment operations.")
        nid, name, encoded = op["note_id"], op["filename"], op["data_base64"]
        if type(nid) is not int or str(nid) not in snapshot["sources"]:
            raise OperationError("Select the document that will get the file.")
        if (not isinstance(name, str) or not NAME.fullmatch(name)
                or ".." in name or Path(name).suffix.lower() not in TEXT_EXT | BINARY_EXT):
            raise OperationError("Invalid generated file name or type.")
        if (nid, name.casefold()) in names:
            raise OperationError("Use unique file names for each document.")
        names.add((nid, name.casefold()))
        if not isinstance(encoded, str) or len(encoded) > ((MAX_FILE_BYTES + 2)//3)*4:
            raise OperationError("Generated file exceeds the size limit.")
        try:
            data = base64.b64decode(encoded, validate=True)
            if base64.b64encode(data).decode("ascii") != encoded:
                raise ValueError()
            if Path(name).suffix.lower() in TEXT_EXT:
                if "\x00" in data.decode("utf-8"):
                    raise ValueError()
        except (ValueError, UnicodeError, binascii.Error):
            raise OperationError("Invalid generated file contents.") from None
        total += len(data)
        if not 1 <= len(data) <= MAX_FILE_BYTES or total > MAX_TOTAL_BYTES:
            raise OperationError("Generated files exceed the size limits or are empty.")
        item = {"action": "attach", "note_id": nid, "filename": name,
                "data_base64": encoded, "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
        if normalized and item != op:
            raise OperationError("Generated file digest or size is invalid.")
        result.append(item)
    return result


def write_file(path, data):
    """Create a private file; a retry can reuse only an exact orphan from this plan."""
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                    or info.st_nlink != 1 or info.st_mode & 0o077
                    or info.st_size != len(data) or stream.read(len(data)+1) != data):
                raise OSError("Existing generated file differs.")
        return False
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return True


def apply(plan, payload):
    """File-only plan. Publish bytes before DB commit, never delete on ambiguous commit."""
    from . import ai_operations as plans
    ops = validate(payload["operations"], payload["snapshot"], normalized=True)
    root = Path(current_app.config["UPLOAD_FOLDER"])
    created, results = [], []
    try:
        for index, op in enumerate(ops):
            note = scoped_get(Note, op["note_id"])
            # Deterministic server path, no caller path and no overwrite.
            stored = "script-" + plan.id + "-" + str(index) + Path(op["filename"]).suffix.lower()
            if Attachment.query.filter_by(stored_name=stored).first():
                raise OperationError("Generated file storage conflict.", 409)
            data = base64.b64decode(op["data_base64"], validate=True)
            path = root / stored
            if write_file(path, data):
                created.append(path)
            # No document parsers run on untrusted generated files. Text is
            # already validated above; binary files are opaque downloads.
            attachment = Attachment(note_id=note.id, original_name=op["filename"], stored_name=stored,
                 mime_type="application/octet-stream", size_bytes=len(data),
                 extracted_text=data.decode("utf-8") if path.suffix in TEXT_EXT else "")
            db.session.add(attachment)
            db.session.flush()
            results.append({"action": "attach", "note_id": note.id, "title": note.title,
                "attachment_id": attachment.id, "filename": op["filename"], "size_bytes": len(data),
                "sha256": op["sha256"], "origin": payload["origin"]})
        # Ensure directory entries are durable before referencing them in SQL.
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        plans.close(plan, "applied")
        plan.result_json = plans.canonical(results)
        db.session.flush()
    except Exception:
        db.session.rollback()
        for path in created:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass  # private unreferenced orphan, never served by Notes
        raise
    # A database connection failure during COMMIT can have an unknown result.
    # Retain the files; a retry returns the receipt or verifies/reuses the bytes.
    db.session.commit()
    return plans.summary(plan)
