"""Test inline raster layout and export ordering with a synthetic parsed tree."""
import base64
from io import BytesIO
import unittest
from unittest.mock import patch

import fitz
from docx import Document

from notes_app.document_export import Node, Layout, html_document, word_document, pdf_document, graphic_size, inline_equation
from notes_app.export_graphics import candidates, manifest, attach_graphics, MAX_ASSETS, ExportError


def formula(source=r"\(P=VI\)"):
    return Node("span", {"class": "notes-inline-equation"}, [source])


def png():
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 100, 48), False)
    pix.clear_with(90)
    return base64.b64encode(pix.tobytes("png")).decode()


class InlineExportTests(unittest.TestCase):
    def test_existing_graphic_indexes_are_preserved_and_inline_fills_remaining_slots(self):
        eq = formula()
        attachment = Node("img", {"src": "attachments/1"})
        block = Node("pre", children=[Node("code", {"class": "language-math"}, ["R=V/I"])])
        root = Node("div", children=[Node("p", children=[eq]), attachment, block, *[formula() for _ in range(20)]])
        self.assertEqual([kind for _, kind in candidates(root).values()][:3], ["attachment", "math", "inline-math"])
        with patch("notes_app.export_graphics.model", return_value=root):
            blocks, omitted = manifest("unused")
        self.assertEqual(blocks[:2], [{"id": "1", "kind": "math", "source": "R=V/I"}, {"id": "2", "kind": "inline-math", "source": "P=VI"}])
        self.assertEqual(len(blocks), MAX_ASSETS - 1)
        self.assertEqual(omitted, 7)
        with self.assertRaises(ExportError):
            attach_graphics(root, {"0": png()}, lambda _: None)
        with self.assertRaises(ExportError):
            attach_graphics(root, {str(MAX_ASSETS): png()}, lambda _: None)

    def test_non_literal_or_nested_markup_is_not_an_equation(self):
        wrong = formula("P=VI")
        nested = Node("span", {"class": "notes-inline-equation"}, [Node("em", children=[r"\(P=VI\)"])])
        literal = Node("code", children=[formula()])
        self.assertIsNone(inline_equation(wrong))
        self.assertIsNone(inline_equation(nested))
        self.assertEqual(candidates(Node("div", children=[wrong, nested, literal])), {})

    def test_inline_picture_stays_in_sentence_with_source_fallback(self):
        good, missing = formula(), formula(r"\(R=V/I\)")
        root = Node("div", children=[Node("p", children=["Power ", good, ", resistance ", missing, "."])])
        attach_graphics(root, {"0": png()}, lambda _: None)
        self.assertEqual(graphic_size(good, Layout()), (25.0, 12.0))
        html = html_document("Fixture", root, enhanced=True).decode()
        self.assertIn('Power <img src="data:image/png;base64,', html)
        self.assertIn(r'alt="\(P=VI\)"', html)
        self.assertIn(r", resistance <span>\(R=V/I\)</span>.", html)
        self.assertNotIn('class="source-label">', html)
        doc = Document(BytesIO(word_document("Fixture", root, enhanced=True)))
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertEqual(doc.inline_shapes[0]._inline.docPr.get("descr"), r"\(P=VI\)")
        self.assertEqual(doc.paragraphs[-1].text, r"Power , resistance \(R=V/I\).")
        pdf_bytes = pdf_document("Fixture", root, enhanced=True)
        with fitz.open(stream=pdf_bytes, filetype="pdf") as pdf:
            self.assertEqual(sum(len(p.get_image_info()) for p in pdf), 1)
            self.assertIn(r"\(R=V/I\)", "".join(p.get_text() for p in pdf))
