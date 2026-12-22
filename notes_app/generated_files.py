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


def validate(ops, snapshot, *, normalized=False, all_ops=None, indices=None):
    if not isinstance(ops, list) or not 1 <= len(ops) <= MAX_FILES:
        raise OperationError("Choose one to four generated files.")
    result, total, names = [], 0, set()
    for index, op in zip(indices if indices is not None else range(len(ops)), ops):
        if not isinstance(op,dict):
            raise OperationError("Invalid file operation.")
        target = "output_index" if "output_index" in op else "note_id"
        keys = {"action", target, "filename", "data_base64"}
        if normalized:
            keys |= {"size_bytes", "sha256"}
        if not isinstance(op, dict) or set(op) != keys or op["action"] != "attach":
            raise OperationError("Invalid generated attachment operation fields.")
        nid, name, encoded = op[target], op["filename"], op["data_base64"]
        if target == "note_id":
            if type(nid) is not int or str(nid) not in snapshot["sources"]:
                raise OperationError("Select the document that will get the file.")
        elif (type(nid) is not int or all_ops is None or not 0 <= nid < index
              or all_ops[nid].get("action") not in ("create","merge","split")):
            raise OperationError("Attachment must reference an earlier new document operation.")
        if (not isinstance(name, str) or not NAME.fullmatch(name)
                or ".." in name or Path(name).suffix.lower() not in TEXT_EXT | BINARY_EXT):
            raise OperationError("Invalid generated file name or type.")
        if (target, nid, name.casefold()) in names:
            raise OperationError("Use unique file names for each document.")
        names.add((target, nid, name.casefold()))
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
        item = {"action": "attach", target: nid, "filename": name,
                "data_base64": encoded, "size_bytes": len(data),
                "sha256": hashlib.sha256(data).hexdigest()}
        if normalized and item != op:
            raise OperationError("Generated file digest or size is invalid.")
        result.append(item)
    return result



def normalize_batch(ops, snapshot, *, normalized=False):
    """Keep output indexes stable while validating both allowlists separately."""
    from . import ai_operations as plans
    if not isinstance(ops,list) or not 1 <= len(ops) <= plans.MAX_OPERATIONS:
        raise OperationError("Choose one to twenty operations.")
    if any(not isinstance(o,dict) or o.get("action") not in ("create","update","merge","split","attach") for o in ops):
        raise OperationError("Only document and attachment operations are supported.")
    docs=[i for i,o in enumerate(ops) if o["action"]!="attach"]
    files=[i for i,o in enumerate(ops) if o["action"]=="attach"]
    result=list(ops)
    if docs:
        for i,o in zip(docs,plans.normalize_operations({"operations":[ops[i] for i in docs]},snapshot)):
            result[i]=o
    for i,o in zip(files,validate([ops[i] for i in files],snapshot,normalized=normalized,all_ops=result,indices=files)):
        result[i]=o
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
    """Apply documents and files in one DB transaction; never unlink on ambiguous commit."""
    from . import ai_operations as plans
    ops = normalize_batch(payload["operations"], payload["snapshot"], normalized=True)
    root = Path(current_app.config["UPLOAD_FOLDER"])
    created, results = [], [None]*len(ops)
    try:
        doc_indices=[i for i,o in enumerate(ops) if o["action"]!="attach"]
        for i,r in zip(doc_indices,plans.apply_document_operations([ops[i] for i in doc_indices],payload["snapshot"])):
            results[i]=r
        for index, op in enumerate(ops):
            if op["action"]!="attach":
                continue
            nid=op["note_id"] if "note_id" in op else results[op["output_index"]]["note_id"]
            note = scoped_get(Note, nid)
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
            results[index]={"action": "attach", "note_id": note.id, "title": note.title,
                "attachment_id": attachment.id, "filename": op["filename"], "size_bytes": len(data),
                "sha256": op["sha256"], "origin": payload["origin"]}
        # Fingerprint final document state, including its new attachments.
        for index in doc_indices:
            r=results[index]
            note=scoped_get(Note,r["note_id"])
            db.session.expire(note,["attachments"])
            r["after_digest"]=plans.note_fingerprint(note)
            r["origin"]=payload["origin"]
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


def receipt_batch(results):
    """Recognize Phase 8D receipts, including receipts made before undo existed."""
    if not isinstance(results, list) or not 1 <= len(results) <= 20:
        return False
    ids, docs, files = set(), set(), []
    for r in results:
        if not isinstance(r,dict):
            return False
        if r.get("action") != "attach":
            nid=r.get("note_id")
            fingerprint=r.get("after_digest")
            origin=r.get("origin")
            if (r.get("action") not in ("create","update","merge","split") or type(nid) is not int
                    or not 1 <= nid <= 2**63-1 or nid in docs or not isinstance(fingerprint,str)
                    or not re.fullmatch(r"[0-9a-f]{64}",fingerprint)
                    or not isinstance(origin,dict) or origin.get("kind")!="script"
                    or origin.get("runtime")!="notes-podman-python-1"):
                return False
            docs.add(nid)
            continue
        files.append(r)
        name, sha, size, aid, nid = (r.get(k) for k in
            ("filename", "sha256", "size_bytes", "attachment_id", "note_id"))
        origin = r.get("origin")
        if (not isinstance(name, str) or not NAME.fullmatch(name) or ".." in name
                or Path(name).suffix.lower() not in TEXT_EXT | BINARY_EXT
                or not isinstance(sha, str) or not re.fullmatch(r"[0-9a-f]{64}", sha)
                or type(size) is not int or not 1 <= size <= MAX_FILE_BYTES
                or type(aid) is not int or not 1 <= aid <= 2**63-1 or aid in ids
                or type(nid) is not int or not 1 <= nid <= 2**63-1
                or not isinstance(origin, dict) or origin.get("kind") != "script"
                or origin.get("runtime") != "notes-podman-python-1"):
            return False
        ids.add(aid)
    return 1 <= len(files) <= MAX_FILES and sum(r["size_bytes"] for r in files) <= MAX_TOTAL_BYTES


def receipt_path(plan_id, index, receipt):
    # Plan ID is checked by plans.lookup; never trust the attachment's path.
    return Path(current_app.config["UPLOAD_FOLDER"]) / (
        "script-" + plan_id + "-" + str(index) + Path(receipt["filename"]).suffix.lower())


def read_exact(path, receipt):
    """Read bounded bytes from a regular, private, single-link file only."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_nlink != 1 or info.st_mode & 0o077
                or info.st_size != receipt["size_bytes"]):
            raise OSError("Generated file identity differs.")
        data = stream.read(MAX_FILE_BYTES + 1)
    if len(data) != receipt["size_bytes"] or hashlib.sha256(data).hexdigest() != receipt["sha256"]:
        raise OSError("Generated file contents differ.")
    return data, info


def receipt_attachment(plan_id, index, receipt):
    path = receipt_path(plan_id, index, receipt)
    a = scoped_get(Attachment, receipt["attachment_id"])
    if (not a or a.note_id != receipt["note_id"] or a.stored_name != path.name
            or a.original_name != receipt["filename"] or a.size_bytes != receipt["size_bytes"]
            or a.mime_type != "application/octet-stream"):
        raise OperationError("A generated attachment is missing or has changed. No files were removed.", 409)
    try:
        data, _ = read_exact(path, receipt)
    except OSError:
        raise OperationError("A generated file is missing or has changed. No files were removed.", 409) from None
    return a, data


def receipt_download(plan_id, index):
    from . import ai_operations as plans
    plan = plans.lookup(plan_id)
    state = plans.summary(plan)
    results = state["result"]
    if state["status"] != "applied" or not receipt_batch(results) or not 0 <= index < len(results) or results[index]["action"]!="attach":
        raise OperationError("Generated file unavailable.", 404)
    receipt = results[index]
    _, data = receipt_attachment(plan_id, index, receipt)
    return data, receipt["filename"]


def cleanup_undone(plan_id, fallback):
    """Run under a fresh DB lock only after logical undo is confirmed.

    Never remove files during an uncertain commit. Keep pending flags until a
    subsequent transaction confirms cleanup, so a crash permits a safe retry.
    """
    from . import ai_operations as plans
    try:
        plans.lock()
        plan = plans.lookup(plan_id)
        state = plans.summary(plan)
        results = state["result"]
        if state["status"] != "undone" or not receipt_batch(results):
            db.session.rollback()
            return fallback
        for index, r in enumerate(results):
            if r["action"]!="attach" or not r.get("cleanup_pending"):
                continue
            path = receipt_path(plan_id, index, r)
            if Attachment.query.filter_by(stored_name=path.name).first():
                continue
            try:
                _, info = read_exact(path, r)
                current = path.lstat()
                if ((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) !=
                        (current.st_dev, current.st_ino, current.st_size, current.st_mtime_ns, current.st_ctime_ns)):
                    continue
                path.unlink()
            except FileNotFoundError:
                pass
            except OSError:
                continue  # Leave changed/unsafe bytes for administrator review.
            r["cleanup_pending"] = False
        # Persist directory removals before recording successful cleanup.
        fd = os.open(current_app.config["UPLOAD_FOLDER"], os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
        # If the cleanup status commit is uncertain, an exact retry will see
        # absent paths and clear their flags without touching any other file.
        plan.result_json = plans.canonical(results)
        result = plans.summary(plan)
        db.session.commit()
        return result
    except Exception:
        db.session.rollback()
        return fallback


def undo(plan, state):
    """Undo file-only or mixed plans after verifying every affected object."""
    from datetime import datetime
    from . import ai_operations as plans
    results = state["result"]
    if not receipt_batch(results):
        raise OperationError("Invalid file recovery receipt.", 409)
    if state["status"] == "undone":
        if state.get("cleanup_pending"):
            plan_id = plan.id
            db.session.rollback()  # Release the current lock before cleanup.
            return cleanup_undone(plan_id, state)
        return state
    # Check every attachment before making any changes.
    file_rows=[(i,r) for i,r in enumerate(results) if r["action"]=="attach"]
    attachments = [receipt_attachment(plan.id, i, r)[0] for i,r in file_rows]
    pending=plans.prepare_document_undo([r for r in results if r["action"]!="attach"])
    now = datetime.utcnow()
    plans.undo_document_changes(pending,now)
    for (_,r), attachment in zip(file_rows, attachments):
        db.session.delete(attachment)
        r["undone_at"] = now.isoformat()+"Z"
        r["cleanup_pending"] = True
    plan.result_json = plans.canonical(results)
    db.session.flush()
    fallback = plans.summary(plan)
    plan_id = plan.id
    # Physically remove nothing until commit returns successfully.
    db.session.commit()
    return cleanup_undone(plan_id, fallback)
