"""Private, bounded comparison recovery files; no note or database mutation."""
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
import time
import uuid

MAX_BODY = 200_000
MAX_FILE = 1_250_000
TTL_SECONDS = 30 * 24 * 60 * 60


class DraftError(ValueError):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def namespace(*values):
    return hashlib.sha256(json.dumps(values, separators=(",", ":")).encode()).hexdigest()


def validate_payload(data):
    if not isinstance(data, dict) or set(data) != {"expected_updated_at", "expected_token", "content", "incomplete", "history_revision"}:
        raise DraftError("Invalid comparison draft request.")
    if not isinstance(data["expected_updated_at"], str) or len(data["expected_updated_at"]) > 64:
        raise DraftError("Invalid source revision.")
    token = data["expected_token"]
    if token is not None and (not isinstance(token, str) or not re.fullmatch("[0-9a-f]{32}", token)):
        raise DraftError("Invalid draft token.")
    body = data["content"]
    if not isinstance(body, str) or type(data["incomplete"]) is not bool:
        raise DraftError("Invalid draft content.")
    try:
        if len(body.encode("utf-16-le")) // 2 > MAX_BODY:
            raise DraftError("Draft exceeds 200000 characters.", 413)
    except UnicodeError:
        raise DraftError("Invalid Unicode in draft.") from None
    if data["incomplete"] and not body.strip():
        raise DraftError("No partial text to save.")
    history = data["history_revision"]
    if history is not None and (type(history) is not int or not 0 < history <= 2**53 - 1):
        raise DraftError("Invalid historical revision.")
    return data


class DraftStore:
    """Caller serializes writes/deletes using the Notes structure-write lock."""
    def __init__(self, root: Path):
        self.root = Path(root)

    def path(self, note_id):
        if type(note_id) is not int or note_id < 1:
            raise DraftError("Invalid note.")
        return self.root / f"{note_id}.json"

    def read(self, note_id, owner):
        try:
            with self.path(note_id).open("rb") as source:
                data = source.read(MAX_FILE + 1)
        except FileNotFoundError:
            return None
        try:
            if len(data) > MAX_FILE:
                raise ValueError()
            record = json.loads(data)
            if record["format"] != 1 or record["note_id"] != note_id:
                raise ValueError()
            if record["owner"] != owner:
                raise DraftError("Stored recovery belongs to a different owner scope.", 403)
            validate_payload({"expected_updated_at": record["base_version"], "expected_token": record["token"],
                              "content": record["content"], "incomplete": record["incomplete"],
                              "history_revision": record["history_revision"]})
            if not record["token"] or not isinstance(record["created_at"], str) or type(record["saved_at"]) is not int:
                raise ValueError()
            return record
        except DraftError:
            raise
        except (ValueError, KeyError, TypeError):
            raise DraftError("Stored recovery is invalid; contact the administrator.", 409) from None

    def status(self, note_id, owner, version, created_at, now=None):
        record = self.read(note_id, owner)
        if record is None:
            return {"status": "none"}
        now = int(time.time()) if now is None else now
        status = "ready"
        if record["saved_at"] > now or now - record["saved_at"] >= TTL_SECONDS:
            status = "expired"
        elif record["base_version"] != version or record["created_at"] != created_at:
            status = "stale"
        result = {"status": status, "note_id": note_id, "base_version": record["base_version"],
                  "token": record["token"], "saved_at": record["saved_at"]}
        if status == "ready":
            result.update(content=record["content"], incomplete=record["incomplete"], history_revision=record["history_revision"])
        return result

    def save(self, note_id, owner, version, created_at, data, now=None):
        data = validate_payload(data)
        if data["expected_updated_at"] != version:
            raise DraftError("Document changed. Reload before saving a recovery draft.", 409)
        old = self.read(note_id, owner)
        if data["expected_token"] != (old["token"] if old else None):
            raise DraftError("Server recovery changed. Reopen recovery before replacing it.", 409)
        record = {"format": 1, "note_id": note_id, "owner": owner,
                  "base_version": version, "created_at": created_at, "token": uuid.uuid4().hex,
                  "saved_at": int(time.time()) if now is None else now,
                  "content": data["content"], "incomplete": data["incomplete"], "history_revision": data["history_revision"]}
        raw = json.dumps(record, ensure_ascii=False, separators=(",", ":")).encode()
        if len(raw) > MAX_FILE:
            raise DraftError("Draft exceeds storage limit.", 413)
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(prefix=".draft-", dir=self.root)
        try:
            with os.fdopen(fd, "wb") as target:
                target.write(raw)
                target.flush()
                os.fsync(target.fileno())
            os.replace(temp, self.path(note_id))
        finally:
            Path(temp).unlink(missing_ok=True)
        return self.status(note_id, owner, version, created_at, now=record["saved_at"])

    def delete(self, note_id, owner, token):
        old = self.read(note_id, owner)
        if old is None or old["token"] != token:
            raise DraftError("Server recovery changed. Reopen recovery before deleting it.", 409)
        self.path(note_id).unlink()
