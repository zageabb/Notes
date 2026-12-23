"""Callout parsing and real export engines on focused fixtures."""
from io import BytesIO
import unittest
from xml.etree.ElementTree import fromstring

import fitz
from docx import Document
from docx.shared import RGBColor

from notes_app.callouts import CALLOUTS, callout_attribute, mark_callouts
from notes_app.document_export import Node, html_document, word_document, pdf_document


class CalloutTests(unittest.TestCase):
    def test_only_first_standalone_marker_in_quote(self):
        root = fromstring(r"""<div>
        <blockquote><p>[!NOTE]
Read **instructions**.</p><ul><li>Item</li></ul>
        <blockquote><p>[!tip]
Nested tip.</p></blockquote></blockquote>
        <blockquote><p>[!WARNING]</p><p>Separate paragraph.</p></blockquote>
        <blockquote><p>[!IMPORTANT]
Important message.</p></blockquote>
        <blockquote><p>[!CAUTION]
Caution message.</p></blockquote>
        <blockquote><p>[!UNKNOWN]
Unknown type.</p></blockquote>
        <blockquote><p>[!NOTE] same line.</p></blockquote>
        <blockquote><p>\[!NOTE]
Escaped.</p></blockquote>
        <blockquote><p>`[!NOTE]`</p></blockquote>
        <blockquote><p>Ordinary quote.</p><p>[!TIP]
Not first.</p></blockquote>
        <p>[!WARNING]</p><pre><code>[!NOTE]</code></pre>
        </div>""")
        mark_callouts(root)
        styled = [q for q in root.iter("blockquote") if q.get("class")]
        self.assertEqual([q.get("class") for q in styled], [
            "notes-callout-note", "notes-callout-tip", "notes-callout-warning", "notes-callout-important", "notes-callout-caution"])
        self.assertEqual([q[0].find("strong").text for q in styled], ["Note", "Tip", "Warning", "Important", "Caution"])
        self.assertEqual(styled[0][1].text, "Read **instructions**.")
        self.assertEqual(styled[2][1].text, "Separate paragraph.")
        self.assertEqual(styled[0].find("ul/li").text, "Item")
        mark_callouts(root)
        self.assertEqual(len(root.findall(".//strong")), 5)

    def test_allowlisted_classes_only(self):
        for css_class in CALLOUTS:
            self.assertTrue(callout_attribute("blockquote", "class", css_class))
        self.assertFalse(callout_attribute("blockquote", "class", "notes-callout-custom"))
        self.assertFalse(callout_attribute("blockquote", "class", "notes-callout-note custom"))
        self.assertFalse(callout_attribute("blockquote", "style", "notes-callout-note"))
        self.assertFalse(callout_attribute("div", "class", "notes-callout-note"))

    def test_label_and_body_in_real_exports(self):
        root = Node("div", children=[
            Node("blockquote", {"class": cls}, [
                "\n", Node("p", children=[Node("strong", children=[label])]), "\n",
                Node("p", children=["Inspect ", Node("em", children=["panel"])]), "\n",
                Node("ul", children=[Node("li", children=["Record result."])]),
            ]) for cls, (label, _) in CALLOUTS.items()
        ] + [Node("blockquote", {"class": "arbitrary"}, [Node("p", children=["Ordinary quote."])])])
        html = html_document("Fixture", root).decode()
        doc = Document(BytesIO(word_document("Fixture", root)))
        for cls, (label, colour) in CALLOUTS.items():
            self.assertIn(f'<blockquote class="{cls}">', html)
            p = next(p for p in doc.paragraphs if p.text == label)
            self.assertTrue(p.runs[0].bold and p.paragraph_format.keep_with_next)
            self.assertEqual(p.runs[0].font.color.rgb, RGBColor.from_string(colour))
        self.assertEqual(sum(p.text == "Inspect panel" for p in doc.paragraphs), 5)
        self.assertEqual(sum("Record result." in p.text for p in doc.paragraphs), 5)
        self.assertNotIn('class="arbitrary"', html)
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            text = "\n".join(p.get_text() for p in pdf)
            for label, _ in CALLOUTS.values():
                self.assertIn(label, text)
            self.assertEqual(text.count("Inspect panel"), 5)
            self.assertEqual(text.count("Record result."), 5)
