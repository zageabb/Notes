"""Test formatting syntax and real export engines on a synthetic parsed tree."""
from io import BytesIO
import unittest
import unicodedata

import fitz
from docx import Document

from notes_app.markdown_formatting import STRIKE_RE, HIGHLIGHT_RE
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

    def test_highlight_delimiter_is_bounded(self):
        self.assertEqual([m.group("body") for m in HIGHLIGHT_RE.finditer("==Review== and ==**check**==.")], ["Review", "**check**"])
        for sample in ("===long===", "== leading==", "==trailing ==", "==split\nline==", "==unfinished", "====", "==" + "a" * 10001 + "=="):
            self.assertIsNone(HIGHLIGHT_RE.search(sample), sample[:30])

    def test_extended_inline_formatting_native_word_and_pdf(self):
        from docx.enum.text import WD_COLOR_INDEX
        root = Node("div", children=[Node("p", children=[
            Node("mark", children=["Review ", Node("strong", children=["now"])]),
            " ", Node("u", children=["underline"]), " H",
            Node("sub", children=["2"]), "O x", Node("sup", children=["3"]),
            " ", Node("sup", children=[Node("sub", children=["inner"])]), " ordinary",
        ])])
        html = html_document("Fixture", root).decode()
        self.assertIn("<mark>Review <strong>now</strong></mark>", html)
        self.assertIn("<u>underline</u> H<sub>2</sub>O x<sup>3</sup>", html)
        doc = Document(BytesIO(word_document("Fixture", root)))
        runs = {r.text:r for p in doc.paragraphs for r in p.runs}
        self.assertEqual(runs["Review "].font.highlight_color, WD_COLOR_INDEX.YELLOW)
        self.assertTrue(runs["now"].bold)
        self.assertEqual(runs["now"].font.highlight_color, WD_COLOR_INDEX.YELLOW)
        self.assertTrue(runs["underline"].underline)
        self.assertTrue(runs["2"].font.subscript)
        self.assertTrue(runs["3"].font.superscript)
        self.assertTrue(runs["inner"].font.subscript)
        self.assertFalse(runs["inner"].font.superscript)
        self.assertIsNone(runs[" ordinary"].font.highlight_color)
        self.assertFalse(runs[" ordinary"].underline)
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            text = "".join("".join(p.get_text().split()) for p in pdf)
            self.assertIn("ReviewnowunderlineH2Ox3innerordinary", text)
