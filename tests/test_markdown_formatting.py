"""Test formatting syntax and real export engines on a synthetic parsed tree."""
from io import BytesIO
import unittest
import unicodedata

import fitz
from docx import Document

from notes_app.markdown_formatting import STRIKE_RE
from notes_app.document_export import Node, html_document, word_document, pdf_document


class MarkdownFormattingTests(unittest.TestCase):
    def test_strike_delimiters_are_bounded_and_conservative(self):
        source = "Use ~~old **part**~~ and ~~second~~."
        self.assertEqual([m.group("body") for m in STRIKE_RE.finditer(source)], ["old **part**", "second"])
        for sample in ("~~~fence~~~", "~~ leading~~", "~~trailing ~~", "~~multi\nline~~", "~~unfinished", "~~" + "a" * 10001 + "~~"):
            self.assertIsNone(STRIKE_RE.search(sample), sample[:30])

    def test_real_exports_preserve_strike_and_definition_boundaries(self):
        root = Node("div", children=[
            Node("p", children=["Use ", Node("del", children=["old ", Node("strong", children=["part"])]), " instead."]),
            Node("dl", children=[
                Node("dt", children=["Rated voltage"]),
                Node("dd", children=["Voltage during normal operation."]),
                Node("dt", children=["Current"]),
                Node("dd", children=[Node("p", children=["First definition paragraph."]), Node("p", children=["Second definition paragraph."])]),
            ]),
        ])
        html = html_document("Fixture", root).decode()
        self.assertIn("<del>old <strong>part</strong></del>", html)
        self.assertIn("<dl><dt>Rated voltage</dt><dd>Voltage during normal operation.</dd>", html)
        doc = Document(BytesIO(word_document("Fixture", root)))
        paras = {p.text: p for p in doc.paragraphs}
        p = paras["Use old part instead."]
        old = next(r for r in p.runs if r.text == "old ")
        part = next(r for r in p.runs if r.text == "part")
        self.assertTrue(old.font.strike)
        self.assertTrue(part.bold and part.font.strike)
        self.assertFalse(p.runs[0].font.strike)
        self.assertTrue(paras["Rated voltage"].runs[0].bold)
        self.assertGreater(paras["Voltage during normal operation."].paragraph_format.left_indent, paras["Rated voltage"].paragraph_format.left_indent)
        self.assertIn("First definition paragraph.", paras)
        self.assertIn("Second definition paragraph.", paras)
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            text = unicodedata.normalize("NFKC", " ".join(p.get_text() for p in pdf))
            for phrase in ("old", "part", "Rated voltage", "Voltage during normal operation.", "First definition paragraph.", "Second definition paragraph."):
                self.assertIn(phrase, text)
