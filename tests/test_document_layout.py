"""Layout markers and real formatted output on parsed trees."""
from io import BytesIO
import unittest
from xml.etree.ElementTree import fromstring, Element, SubElement

import fitz
from docx import Document

from notes_app.document_layout import mark_layout, populate_toc, MAX_HEADINGS
from notes_app.document_export import Node, html_document, word_document, pdf_document


class DocumentLayoutTests(unittest.TestCase):
    def test_nested_contents_and_marker_scope(self):
        root = fromstring(r"""<div><p>[TOC]</p><h2>First</h2><h4><strong>Deep</strong></h4>
          <p>[PAGEBREAK]</p><h1>Second</h1><p>[TOC]</p><p>\[TOC]</p>
          <blockquote><p>[PAGEBREAK]</p></blockquote><pre><code>[TOC]</code></pre><p>[PAGEBREAK]</p>
        </div>""")
        mark_layout(root)
        populate_toc(root)
        toc = root.find("div")
        self.assertEqual(toc.find("p/strong").text, "Contents")
        self.assertEqual([li.find("span").text for li in toc.findall("ul/li")], ["First", "Second"])
        self.assertEqual(toc.find("ul/li/ul/li/span").text, "Deep")
        self.assertEqual(len(root.findall("div[@class='notes-page-break']")), 1)
        self.assertEqual(root[-1].text, "[PAGEBREAK]")
        self.assertEqual(root.find("blockquote/p").text, "[PAGEBREAK]")
        self.assertEqual(root.find("pre/code").text, "[TOC]")
        self.assertEqual(len(root.findall("p")), 3)

    def test_contents_bound_and_invalid_breaks(self):
        root = Element("div")
        SubElement(root, "p").text = "[TOC]"
        for i in range(MAX_HEADINGS + 1):
            SubElement(root, "h2").text = f"Heading {i}"
        mark_layout(root)
        populate_toc(root)
        self.assertEqual(len(root[0].findall("ul/li")), MAX_HEADINGS)
        self.assertIn("limited", root[0][-1].text)
        invalid = fromstring("<div><p>[PAGEBREAK]</p><p>First</p><p>[PAGEBREAK]</p><p>[PAGEBREAK]</p><p>Last</p><p>[PAGEBREAK]</p></div>")
        mark_layout(invalid)
        self.assertFalse(invalid.findall("div"))

    def test_real_export_page_break_and_lookalike_content(self):
        root = Node("div", children=[
            Node("div", {"class":"notes-generated-toc"}, [Node("p", children=[Node("strong", children=["Contents"])]),
                Node("ul", children=[Node("li", children=["First", Node("ul", children=[Node("li", children=["Child"])])])])]),
            Node("p", children=["First page text."]),
            Node("div", {"class":"notes-page-break"}, ["Page break"]),
            Node("p", children=["Second page text."]),
            Node("div", {"class":"notes-page-break"}, [Node("p", children=["Preserve lookalike content."])]),
        ])
        html = html_document("Fixture", root).decode()
        self.assertIn('<div class="notes-page-break"></div>', html)
        self.assertIn("page-break-before:always", html)
        self.assertIn("Preserve lookalike content.", html)
        doc = Document(BytesIO(word_document("Fixture", root)))
        self.assertEqual(len(doc.element.xpath(".//w:br[@w:type='page']")), 1)
        self.assertTrue(any(p.text == "• Child" for p in doc.paragraphs))
        self.assertTrue(any(p.text == "Preserve lookalike content." for p in doc.paragraphs))
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            self.assertEqual(len(pdf), 2)
            self.assertIn("First page text.", pdf[0].get_text())
            self.assertNotIn("Second page text.", pdf[0].get_text())
            self.assertIn("Second page text.", pdf[1].get_text())
            self.assertIn("Preserve lookalike content.", pdf[1].get_text())

    def test_duplicate_heading_keys_and_untrusted_ids_never_link(self):
        from notes_app.document_layout import heading_key
        for bad in ("0", "01", "201", "1\n", "#2", "javascript:alert(1)", None):
            self.assertIsNone(heading_key(bad))
        root = Node("div", children=[
            Node("div", {"class":"notes-generated-toc"}, [Node("ul", children=[
                Node("li", children=[Node("span", {"class":"notes-toc-entry", "data-notes-heading":"1"}, ["Ambiguous"])]),
                Node("li", children=[Node("span", {"class":"notes-toc-entry", "data-notes-heading":"2"}, ["Unique"])]),
            ])]),
            Node("h1", {"data-notes-heading":"1"}, ["A"]),
            Node("h2", {"data-notes-heading":"1"}, ["B"]),
            Node("h2", {"data-notes-heading":"2", "id":"untrusted"}, ["C"]),
        ])
        html = html_document("Fixture", root).decode()
        self.assertNotIn('href="#notes-heading-1"', html)
        self.assertNotIn('id="notes-heading-1"', html)
        self.assertIn('<a href="#notes-heading-2">Unique</a>', html)
        self.assertIn('<h2 id="notes-heading-2">C</h2>', html)
        self.assertNotIn("untrusted", html)
