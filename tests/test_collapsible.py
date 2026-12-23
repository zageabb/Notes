"""Static expanded export of sanitized disclosure trees."""
from io import BytesIO
import unittest

import fitz
from docx import Document

from notes_app.document_export import Node, html_document, word_document, pdf_document


class CollapsibleTests(unittest.TestCase):
    def test_closed_nested_and_open_sections_keep_all_export_content(self):
        root = Node("div", children=[
            Node("details", children=[
                "\n", Node("summary", children=["Reference"]), "\n",
                Node("p", children=[Node("strong", children=["Hidden body."])]),
                Node("details", {"open": ""}, [
                    Node("summary", children=["Nested reference"]),
                    Node("ul", children=[Node("li", children=["Nested item."])]),
                    Node("table", children=[Node("tr", children=[Node("td", children=["Nested cell"])])]),
                    Node("pre", children=[Node("code", {"class": "language-python"}, ['print("ok")'])]),
                ]),
            ]),
            Node("p", children=["After section."]),
        ])
        html = html_document("Fixture", root).decode()
        self.assertEqual(html.count('<div class="notes-expanded-section">'), 2)
        self.assertEqual(html.count('<p class="notes-expanded-summary"><strong>'), 2)
        self.assertNotIn("<details", html)
        self.assertNotIn("<summary", html)
        self.assertIn("Hidden body.", html)
        self.assertIn("Nested cell", html)
        doc = Document(BytesIO(word_document("Fixture", root)))
        paras = {p.text:p for p in doc.paragraphs}
        self.assertTrue(paras["Reference"].runs[0].bold)
        self.assertTrue(paras["Reference"].paragraph_format.keep_with_next)
        self.assertTrue(paras["Nested reference"].runs[0].bold)
        self.assertTrue(paras["Hidden body."].runs[0].bold)
        self.assertTrue(any("Nested item." in p.text for p in doc.paragraphs))
        self.assertEqual(doc.tables[0].cell(0, 0).text, "Nested cell")
        self.assertIn('print("ok")', paras)
        self.assertIn("After section.", paras)
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            text = "\n".join(p.get_text() for p in pdf)
            for phrase in ("Reference", "Hidden body.", "Nested reference", "Nested item.", "Nested cell", 'print("ok")', "After section."):
                self.assertIn(phrase, text)
