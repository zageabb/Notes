"""Focused parsed-tree and actual export engine tests for static endnotes."""
from io import BytesIO
import unittest
from xml.etree.ElementTree import fromstring

import fitz
from docx import Document

from notes_app.footnotes import static_endnotes
from notes_app.document_export import Node, html_document, word_document, pdf_document


class FootnotesTests(unittest.TestCase):
    def test_numbering_repeated_references_and_safe_static_endnotes(self):
        root = fromstring("""<div><p>Check<sup id="fnref:a"><a class="footnote-ref" href="#fn:a">1</a></sup>
        Repeat<sup id="fnref2:a"><a class="footnote-ref" href="#fn:a">1</a></sup>
        Other<sup><a class="footnote-ref" href="#fn:b">2</a></sup>
        <sup><a href="https://example.com">ordinary</a></sup></p>
        <div class="footnote"><hr/><ol><li id="fn:a"><p>Follow <strong>procedure</strong>.
        <a class="footnote-backref" href="#fnref:a">back</a><a class="footnote-backref" href="#fnref2:a">back</a></p></li>
        <li id="fn:b"><p>Record result.<a class="footnote-backref" href="#fnref:b">back</a></p></li></ol></div></div>""")
        root.find(".//ol/li/p").text += "SYNTHETIC_BACKLINK_SPACE"
        static_endnotes(root, backlink_space="SYNTHETIC_BACKLINK_SPACE")
        self.assertNotIn("SYNTHETIC_BACKLINK_SPACE", "".join(root.itertext()))
        self.assertEqual([n.text for n in root.findall(".//sup")[:3]], ["[1]", "[1]", "[2]"])
        self.assertEqual(len(root.findall(".//a")), 1)
        self.assertEqual(root.find(".//a").get("href"), "https://example.com")
        self.assertEqual(root.find(".//strong").text, "Footnotes")
        self.assertEqual(root.findall(".//strong")[1].text, "procedure")
        self.assertEqual(len(root.findall(".//ol/li")), 2)
        static_endnotes(root)
        self.assertEqual(len(root.findall(".//div/p")), 1)

    def test_superscript_and_editable_endnotes_in_real_exports(self):
        root = Node("div", children=[
            Node("p", children=["Check panel.", Node("sup", children=["[1]"]), " Repeat.", Node("sup", children=["[1]"])]),
            Node("p", children=[Node("strong", children=["Footnotes"])]),
            Node("ol", children=[Node("li", children=["\n", Node("p", children=["Follow procedure."]), "\n"])])])
        html = html_document("Fixture", root).decode()
        self.assertEqual(html.count("<sup>[1]</sup>"), 2)
        self.assertIn("<li>\n<p>Follow procedure.</p>\n</li>", html)
        doc = Document(BytesIO(word_document("Fixture", root)))
        self.assertEqual(sum(r.text == "[1]" and r.font.superscript is True for p in doc.paragraphs for r in p.runs), 2)
        self.assertTrue(any(p.text == "1. Follow procedure." for p in doc.paragraphs))
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            text = "\n".join(p.get_text() for p in pdf)
            self.assertEqual(text.count("[1]"), 2)
            self.assertIn("Follow procedure.", text)
