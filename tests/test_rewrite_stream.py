import json
import unittest
from notes_app.rewrite_stream import normalize_content, rewrite_events


class Response:
    def __init__(self, chunks):
        self.chunks = chunks
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.closed = True

    def raise_for_status(self):
        pass

    def iter_content(self, chunk_size):
        yield from self.chunks


def record(value, done=False):
    return (json.dumps({"response": value, "done": done}, ensure_ascii=False) + "\n").encode()


class RewriteEventsTests(unittest.TestCase):
    def test_fragmented_utf8_and_done(self):
        data = record("A 🚀") + record("\r\nB", True)
        response = Response([bytes([b]) for b in data])
        values = [json.loads(x) for x in rewrite_events(lambda: response, {"references": ["fixture"]}, 5)]
        self.assertEqual(values, [
            {"type": "delta", "value": "A 🚀"},
            {"type": "delta", "value": "\r\nB"},
            {"type": "done", "value": "A 🚀\r\nB", "references": ["fixture"]},
        ])
        self.assertTrue(response.closed)

    def test_failed_and_truncated_streams_keep_partial_without_done(self):
        for tail in [b"", b'{"error":"private details"}\n', b"broken\n", record("x" * 200001), record("", True).replace(b'"done": true', b'"done": 1')]:
            response = Response([record("partial"), tail])
            values = [json.loads(x) for x in rewrite_events(lambda: response, {}, 5)]
            self.assertEqual(values[0], {"type": "delta", "value": "partial"})
            self.assertEqual(values[-1]["type"], "error")
            self.assertNotIn("private details", str(values))
            self.assertTrue(response.closed)

    def test_close_on_disconnect(self):
        response = Response([record("partial"), record("more", True)])
        generator = rewrite_events(lambda: response, {}, 5)
        self.assertEqual(json.loads(next(generator))["type"], "delta")
        generator.close()
        self.assertTrue(response.closed)

    def test_fenced_markdown_normalized_only_on_completion(self):
        response = Response([record("```markdown\n"), record("# Heading\n```", True)])
        values = [json.loads(x) for x in rewrite_events(lambda: response, {}, 5)]
        self.assertEqual(values[-1], {"type": "done", "value": "# Heading"})

    def test_technical_fences_are_preserved(self):
        for content in ("```mermaid\ngraph TD; A-->B\n```", "```python\nprint(1)\n```", "```\nplain code\n```", "```markdown-example\nexample\n```"):
            with self.subTest(content=content):
                self.assertEqual(normalize_content(content), content)
                values = [json.loads(x) for x in rewrite_events(lambda: Response([record(content, True)]), {}, 5)]
                self.assertEqual(values[-1], {"type": "done", "value": content})
        nested = "```python\nprint(1)\n```"
        self.assertEqual(normalize_content("```markdown\n" + nested + "\n```"), nested)
