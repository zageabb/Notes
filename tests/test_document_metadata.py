"""Bounded front matter and source-preserving Markdown export."""
import unittest
from notes_app.document_metadata import split_front_matter, metadata_html, markdown_with_title


class DocumentMetadataTests(unittest.TestCase):
    def test_strict_scalar_header_and_exact_body(self):
        source = "---\r\ntitle: Technical report\r\nauthor: 'O''Neil'\r\ndate: 2026-12-23\r\nversion: 1.0\r\n---\r\n\r\n# Body\r\n"
        fields, body = split_front_matter(source)
        self.assertEqual(fields, {"title": "Technical report", "author": "O'Neil", "date": "2026-12-23", "version": "1.0"})
        self.assertEqual(body, "\r\n# Body\r\n")
        exported = markdown_with_title("Library title", source)
        self.assertTrue(exported.startswith(source[:source.index("\r\n\r\n# Body") + 2]))
        self.assertEqual(split_front_matter(exported)[0], fields)
        self.assertIn("# Library title", exported)
        self.assertIn(body, exported)
        self.assertEqual(markdown_with_title("Title", "Body"), "# Title\n\nBody\n")

    def test_unsupported_headers_are_never_partially_consumed(self):
        invalid = [
            "---\ntitle: A\nunknown: B\n---\nBody",
            "---\ntitle: A\ntitle: B\n---\n",
            "---\nauthor: [A, B]\n---\n",
            "---\nauthor: !!python/object:foo\n---\n",
            "---\nauthor: &alias foo\n---\n",
            "---\nauthor: *alias\n---\n",
            "---\ndescription: |\n  text\n---\n",
            "---\nauthor: A # comment\n---\n",
            "---\ndate: 2026-02-30\n---\n",
            "---\nauthor: A\n",
            "\n---\nauthor: A\n---\n",
            "```yaml\n---\nauthor: A\n---\n```",
            "---\n---\n",
            "---\nauthor: " + "x" * 256 + "\n---\n",
            '---\nauthor: "line\\nnew"\n---\n',
        ]
        for source in invalid:
            with self.subTest(source=source):
                self.assertEqual(split_front_matter(source), ({}, source))

    def test_metadata_values_are_text_not_html_or_markdown(self):
        fields, body = split_front_matter('---\nauthor: "<img src=x onerror=alert(1)>"\nsubject: "**bold** & safety"\n---\nBody')
        self.assertEqual(body, "Body")
        html = metadata_html(fields)
        self.assertIn("&lt;img", html)
        self.assertIn("**bold** &amp; safety", html)
        self.assertNotIn("<img", html)
        self.assertNotIn("<strong>bold", html)

    def test_reference_is_document_metadata(self):
        fields, body = split_front_matter("---\nreference: ENG-001\nversion: 2.0\nstatus: Draft\n---\nBody")
        self.assertEqual(fields["reference"], "ENG-001")
        self.assertEqual(body, "Body")
        self.assertIn("<th>Reference</th><td>ENG-001</td>", metadata_html(fields))

    def test_export_profile_is_internal_source_reference_not_printed_property(self):
        source = '---\ntitle: Report\nexportprofile: "server:Corporate profile"\n---\nBody'
        fields, body = split_front_matter(source)
        self.assertEqual(fields["exportprofile"], "server:Corporate profile")
        self.assertEqual(body, "Body")
        self.assertNotIn("Corporate profile", metadata_html(fields))
        self.assertIn('exportprofile: "server:Corporate profile"', markdown_with_title("Report", source))
        self.assertEqual(metadata_html({"exportprofile": "browser:Internal"}), "")
        for value in ["other:Report", "server:", "server: leading", "browser:{{title}}", "browser:" + "x"*61]:
            invalid = '---\nexportprofile: ' + __import__("json").dumps(value) + '\n---\nBody'
            self.assertEqual(split_front_matter(invalid), ({}, invalid))
