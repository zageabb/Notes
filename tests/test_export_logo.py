"""Corporate raster and optional cover metadata in actual output engines."""
import base64
from io import BytesIO
import unittest
import fitz
from docx import Document
from notes_app.document_export import Node, Layout, ExportError, parse_layout, html_document, word_document, pdf_document
from notes_app.export_graphics import normalize_logo, MAX_LOGO_BYTES
from notes_app.print_preview import preview_page


def encoded_image(width=120, height=50):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, width, height), False)
    pix.clear_with(90)
    return base64.b64encode(pix.tobytes("png")).decode()


class ExportLogoTests(unittest.TestCase):
    def test_real_formats_cover_and_preview(self):
        logo = normalize_logo(encoded_image())
        root = Node("div", children=[Node("p", children=["Body text."])])
        layout = parse_layout({"cover": True, "cover_details": True, "cover_alignment": "center", "brand": "Engineering"})
        meta = {"subject": "Panel test", "author": "Gez", "version": "2.1", "status": "Draft", "date": "2026-12-23"}
        html = html_document("Title", root, layout, metadata=meta, logo=logo).decode()
        self.assertIn('alt="Corporate logo"', html)
        self.assertIn("data:image/png;base64,", html)
        self.assertLess(html.index("Subject: Panel test"), html.index("Body text."))
        doc = Document(BytesIO(word_document("Title", root, layout, metadata=meta, logo=logo)))
        self.assertEqual(len(doc.inline_shapes), 1)
        self.assertLessEqual(doc.inline_shapes[0].width.pt, 120)
        self.assertIn("Corporate logo", doc.inline_shapes[0]._inline.xml)
        self.assertIn("Subject: Panel test", [p.text for p in doc.paragraphs])
        self.assertIn('w:type="page"', doc.element.xml)
        data = pdf_document("Title", root, layout, metadata=meta, logo=logo)
        with fitz.open(stream=data, filetype="pdf") as pdf:
            self.assertEqual(len(pdf), 2)
            self.assertEqual(len(pdf[0].get_image_info()), 1)
            self.assertIn("Subject: Panel test", pdf[0].get_text())
            self.assertIn("Body text.", pdf[1].get_text())
        image, count = preview_page(data, 1)
        self.assertEqual(count, 2)
        self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
        plain = html_document("Title", root, Layout(), metadata=meta).decode()
        self.assertNotIn("Corporate logo", plain)
        self.assertNotIn("Subject: Panel test", plain)
        self.assertIn("Body text.", plain)

    def test_invalid_inputs(self):
        for value in ("https://example.invalid/logo.png", "invalid!", base64.b64encode(b"<svg/>").decode(),
                      base64.b64encode(b"x" * (MAX_LOGO_BYTES + 1)).decode(), encoded_image(1201, 1)):
            with self.subTest(length=len(value)):
                with self.assertRaises(ExportError):
                    normalize_logo(value)
        with self.assertRaises(ExportError):
            parse_layout({"cover_details": "true"})
