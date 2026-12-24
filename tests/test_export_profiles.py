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

    def test_custom_styles_and_contrast(self):
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        layout = parse_layout({"accent":"234567","table_tint":"EFEFEF","font":"serif","body_size":13,
                               "cover":True,"cover_alignment":"center","brand":"Fixture Engineering"})
        root = Node("div",children=[Node("h2",children=["Body heading"]),Node("p",children=["Body text."]),
            Node("table",children=[Node("tr",children=[Node("th",children=["Part"])])])])
        html = html_document("Fixture",root,layout).decode()
        assert "#234567" in html and "#EFEFEF" in html
        assert "font-size:13pt;font-family:serif" in html and "text-align:center" in html
        doc = Document(BytesIO(word_document("Fixture",root,layout)))
        assert doc.styles["Normal"].font.name == "Times New Roman"
        assert doc.styles["Normal"].font.size.pt == 13
        assert doc.styles["Heading 2"].font.name == "Times New Roman"
        assert str(doc.styles["Heading 2"].font.color.rgb) == "234567"
        assert "EFEFEF" in doc.tables[0]._tbl.xml
        assert doc.paragraphs[0].alignment == WD_ALIGN_PARAGRAPH.CENTER
        assert doc.paragraphs[1].alignment == WD_ALIGN_PARAGRAPH.CENTER
        with fitz.open(stream=pdf_document("Fixture",root,layout),filetype="pdf") as pdf:
            assert len(pdf) == 2
            spans=[span for block in pdf[1].get_text("dict")["blocks"] if "lines" in block for line in block["lines"] for span in line["spans"]]
            assert any("Body text." in span["text"] and abs(span["size"]-13)<0.1 for span in spans)
            assert any("Body heading" in span["text"] and span["color"]==0x234567 for span in spans)
        for invalid in ({"accent":"ffffff"},{"accent":"123456\n"},{"accent":"#234567"},
                        {"table_tint":"000000"},{"font":"url(remote)"},{"font":[]},
                        {"body_size":True},{"body_size":15},{"cover_alignment":"right"}):
            with self.subTest(value=invalid),self.assertRaises(ExportError):
                parse_layout(invalid)

    def test_cover_variants_and_subtitle_actual_renderers(self):
        root = Node("div", children=[Node("h2", children=["Body heading"]), Node("p", children=["Body text."])])
        for style, size in (("compact", 18), ("report", 30)):
            with self.subTest(style=style):
                layout = parse_layout({"cover":True,"cover_style":style,"cover_subtitle":"Panel <inspection>",
                                       "cover_details":True,"cover_alignment":"center","accent":"234567"})
                meta = {"author":"Gez","status":"Draft"}
                html = html_document("Fixture",root,layout,metadata=meta).decode()
                self.assertIn("Panel &lt;inspection&gt;",html)
                self.assertIn(f".notes-export-cover h1{{font-size:{size}pt}}",html)
                doc = Document(BytesIO(word_document("Fixture",root,layout,metadata=meta)))
                title = next(p for p in doc.paragraphs if p.text=="Fixture")
                self.assertEqual(title.runs[0].font.size.pt,size)
                self.assertIn("Panel <inspection>",[p.text for p in doc.paragraphs])
                self.assertEqual("w:pBdr" in title._p.xml,style=="report")
                with fitz.open(stream=pdf_document("Fixture",root,layout,metadata=meta),filetype="pdf") as pdf:
                    self.assertEqual(len(pdf),2)
                    spans=[span for block in pdf[0].get_text("dict")["blocks"] if "lines" in block for line in block["lines"] for span in line["spans"]]
                    self.assertTrue(any("Fixture" in span["text"] and abs(span["size"]-size)<0.1 for span in spans))
                    self.assertIn("Panel <inspection>",pdf[0].get_text())
                    self.assertIn("Author: Gez",pdf[0].get_text())
                    self.assertIn("Body text.",pdf[1].get_text())
        plain = html_document("Fixture",root,Layout(cover_style="report",cover_subtitle="Hidden")).decode()
        self.assertNotIn("Hidden",plain)
        for invalid in ({"cover_style":"url(remote)"},{"cover_style":[]},{"cover_subtitle":"x"*61},{"cover_subtitle":"bad\ntext"}):
            with self.assertRaises(ExportError):
                parse_layout(invalid)

    def test_running_branding_details_alignment_and_cover_exclusion(self):
        import base64
        from notes_app.export_graphics import normalize_logo
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,120,40), False)
        pix.clear_with(90)
        logo = normalize_logo(base64.b64encode(pix.tobytes("png")).decode())
        root = Node("div", children=[Node("p",children=["Body text."])])
        metadata = {"reference":"ENG-001","version":"2.0","status":"Draft"}
        layout = parse_layout({"cover":True,"margin_mm":15,"header_logo":True,"header_details":True,
                               "header_alignment":"right","running_header":True,"footer":"Internal",
                               "footer_alignment":"center","page_numbers":True,"hide_cover_chrome":True})
        doc = Document(BytesIO(word_document("Fixture",root,layout,metadata=metadata,logo=logo)))
        section = doc.sections[0]
        self.assertTrue(section.different_first_page_header_footer)
        self.assertIn("Corporate header logo",section.header._element.xml)
        self.assertTrue(all(p.alignment==WD_ALIGN_PARAGRAPH.RIGHT for p in section.header.paragraphs))
        self.assertIn("Ref: ENG-001 | Rev: 2.0 | Status: Draft",section.header.paragraphs[-1].text)
        self.assertEqual(section.footer.paragraphs[0].alignment,WD_ALIGN_PARAGRAPH.CENTER)
        self.assertIn("PAGE",section.footer._element.xml)
        self.assertNotIn("Internal",section.first_page_footer._element.xml)
        data = pdf_document("Fixture",root,layout,metadata=metadata,logo=logo)
        with fitz.open(stream=data,filetype="pdf") as pdf:
            self.assertEqual(len(pdf),2)
            self.assertNotIn("Internal",pdf[0].get_text())
            self.assertEqual(len(pdf[0].get_image_info()),1) # cover logo only
            self.assertEqual(len(pdf[1].get_image_info()),1) # running logo only
            self.assertIn("Ref: ENG-001 | Rev: 2.0 | Status: Draft",pdf[1].get_text())
            self.assertIn("Internal | Page 2 of 2",pdf[1].get_text())
            margin = 15*72/25.4
            self.assertLess(fitz.Rect(pdf[1].get_image_info()[0]["bbox"]).y1,margin)
            self.assertIn("Body text.",pdf[1].get_text())
        html = html_document("Fixture",root,layout,metadata=metadata,logo=logo).decode()
        self.assertEqual(html.count("data:image/png;base64,"),1)
        self.assertNotIn("Ref: ENG-001",html)
        for invalid in ({"header_logo":1},{"header_details":"true"},{"header_alignment":[]},
                        {"footer_alignment":"justify"},{"hide_cover_chrome":None}):
            with self.assertRaises(ExportError):
                parse_layout(invalid)
