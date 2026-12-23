"""Real document profile output and strict request validation."""
from io import BytesIO
import unittest

import fitz
from docx import Document
from notes_app.document_export import Node, Layout, ExportError, parse_layout, html_document, word_document, pdf_document


class ExportProfileTests(unittest.TestCase):
    def test_defaults_and_strict_input(self):
        self.assertEqual(parse_layout({}), Layout())
        layout = parse_layout({"profile":"corporate","cover":True,"brand":"ACME","footer":"Internal"})
        self.assertEqual(layout.profile, "corporate")
        for value in ({"profile":[]}, {"profile":"../../custom.docx"}, {"cover":1},
                      {"brand":"a\nb"}, {"footer":None}, {"footer":"x"*61}, {"brand":"\u2603"},
                      {"css":"body{}"}):
            with self.subTest(value=value), self.assertRaises(ExportError):
                parse_layout(value)

    def test_corporate_cover_footer_and_real_pdf_navigation(self):
        root = Node("div", children=[
            Node("div", {"class":"notes-generated-toc"}, [Node("ul", children=[
                Node("li",children=[Node("span", {"class":"notes-toc-entry", "data-notes-heading":"1"}, ["Opening"])]),
            ])]),
            Node("h2", {"data-notes-heading":"1"}, ["Opening"]),
            Node("p", children=["Body text."]),
            Node("table", children=[Node("tr", children=[Node("th", children=["Part"]), Node("th", children=["Qty"])])]),
        ])
        layout = parse_layout({"profile":"corporate","cover":True,"brand":"ACME <Engineering>",
                               "footer":"Internal use", "running_header":True,"page_numbers":True})
        html = html_document("Fixture",root,layout).decode()
        self.assertIn("#174D55",html)
        self.assertIn("ACME &lt;Engineering&gt;",html)
        self.assertIn('class="notes-export-cover"',html)
        self.assertIn('class="notes-export-footer">Internal use',html)
        self.assertIn('href="#notes-heading-1"',html)
        doc = Document(BytesIO(word_document("Fixture",root,layout)))
        self.assertIn("ACME <Engineering>",[p.text for p in doc.paragraphs])
        self.assertEqual(len(doc.element.xpath(".//w:br[@w:type='page']")),1)
        self.assertEqual(str(doc.styles["Heading 2"].font.color.rgb),"174D55")
        self.assertIn("DCEDEA",doc.tables[0]._tbl.xml)
        self.assertIn("Internal use",doc.sections[0].footer.paragraphs[0].text)
        self.assertIn("PAGE",doc.sections[0].footer._element.xml)
        with fitz.open(stream=pdf_document("Fixture",root,layout),filetype="pdf") as pdf:
            self.assertEqual(len(pdf),2)
            self.assertIn("ACME <Engineering>",pdf[0].get_text())
            self.assertNotIn("Body text.",pdf[0].get_text())
            self.assertIn("Body text.",pdf[1].get_text())
            self.assertEqual(pdf.get_toc(),[[1,"Opening",2]])
            self.assertTrue(all("Internal use" in p.get_text() for p in pdf))
            self.assertIn("Page 2 of 2",pdf[1].get_text())
            self.assertEqual(pdf[1].get_links()[0]["page"],1)

    def test_technical_profile_keeps_editable_body_and_default_has_no_cover(self):
        root = Node("div",children=[Node("p",children=["Body text."])])
        doc = Document(BytesIO(word_document("Fixture",root,Layout(profile="technical"))))
        self.assertEqual(doc.styles["Normal"].font.size.pt,10)
        self.assertIn("Body text.",[p.text for p in doc.paragraphs])
        with fitz.open(stream=pdf_document("Fixture",root),filetype="pdf") as pdf:
            self.assertEqual(len(pdf),1)
            self.assertIn("Body text.",pdf[0].get_text())
