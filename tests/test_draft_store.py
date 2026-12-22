import tempfile
import unittest
from pathlib import Path
from notes_app.draft_store import DraftStore, DraftError, TTL_SECONDS


class DraftStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "private"
        self.store = DraftStore(self.root)
        self.data = {"expected_updated_at": "v1", "expected_token": None, "content": "Partial 🚀\r\n",
                     "incomplete": True, "history_revision": None}

    def test_restart_exact_text_permissions_and_owner_boundary(self):
        saved = self.store.save(1, "owner", "v1", "created", self.data, now=100)
        self.assertEqual(saved["status"], "ready")
        self.assertEqual(saved["content"], self.data["content"])
        self.assertEqual(self.store.path(1).stat().st_mode & 0o777, 0o600)
        self.assertEqual(self.root.stat().st_mode & 0o777, 0o700)
        self.assertEqual(DraftStore(self.root).status(1, "owner", "v1", "created", now=101), saved)
        with self.assertRaises(DraftError):
            self.store.status(1, "another-owner", "v1", "created", now=101)
        self.assertEqual(self.store.status(2, "owner", "v1", "created"), {"status":"none"})

    def test_stale_expired_and_reused_note_do_not_return_content(self):
        saved = self.store.save(1, "owner", "v1", "created", self.data, now=100)
        for version, created, now, status in [("v2", "created", 101, "stale"), ("v1", "reused", 101, "stale"),
                                                ("v1", "created", 100 + TTL_SECONDS, "expired")]:
            result = self.store.status(1, "owner", version, created, now=now)
            self.assertEqual(result["status"], status)
            self.assertNotIn("content", result)
            self.assertEqual(result["token"], saved["token"])

    def test_cas_replacement_and_delete(self):
        first = self.store.save(1, "owner", "v1", "created", self.data, now=100)
        with self.assertRaises(DraftError):
            self.store.save(1, "owner", "v1", "created", self.data, now=101)
        replacement = self.store.save(1, "owner", "v2", "created",
            {**self.data, "expected_updated_at":"v2","expected_token":first["token"],"content":"New"}, now=102)
        self.assertNotEqual(first["token"], replacement["token"])
        with self.assertRaises(DraftError):
            self.store.delete(1, "owner", first["token"])
        self.store.delete(1, "owner", replacement["token"])
        self.assertEqual(self.store.status(1, "owner", "v2", "created"), {"status":"none"})

    def test_limits_and_corrupt_store_are_fail_closed(self):
        for payload in [{**self.data,"content":"🚀"*100001}, {**self.data,"incomplete":"true"},
                        {**self.data,"history_revision":True}, {**self.data,"content":"  "}]:
            with self.assertRaises(DraftError):
                self.store.save(1,"owner","v1","created",payload)
        self.assertFalse(self.root.exists())
        self.root.mkdir()
        self.store.path(1).write_text("invalid-json")
        with self.assertRaises(DraftError):
            self.store.status(1,"owner","v1","created")
