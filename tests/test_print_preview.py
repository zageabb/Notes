"""Single-page raster preview from the real formatted PDF renderer."""
import unittest
import fitz
from notes_app.document_export import Node, Layout, pdf_document, ExportError
from notes_app.print_preview import preview_page, valid_preview_page, MAX_PREVIEW_BYTES, MAX_PREVIEW_EDGE


class PrintPreviewTests(unittest.TestCase):
    def test_actual_pdf_pages_and_bounds(self):
        root = Node("div", children=[Node("h2", children=["Saved heading"]), Node("p", children=["Saved document body."])])
        layout = Layout(orientation="landscape", cover=True, brand="Engineering", accent="234567", page_numbers=True)
        data = pdf_document("Fixture", root, layout)
        with fitz.open(stream=data, filetype="pdf") as pdf:
            self.assertEqual(len(pdf), 2)
            self.assertIn("Engineering", pdf[0].get_text())
            self.assertIn("Saved document body.", pdf[1].get_text())
        first, count = preview_page(data, 1)
        second, second_count = preview_page(data, 2)
        self.assertEqual(count, 2)
        self.assertEqual(second_count, count)
        self.assertNotEqual(first, second)
        for image in (first, second):
            self.assertTrue(image.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertLessEqual(len(image), MAX_PREVIEW_BYTES)
            raster = fitz.Pixmap(image)
            self.assertLessEqual(max(raster.width, raster.height), MAX_PREVIEW_EDGE)
            self.assertGreater(raster.width, raster.height)
        with self.assertRaises(ExportError):
            preview_page(data, 3)

    def test_invalid_page_values(self):
        for number in (True, False, None, 0, -1, 201, "1", 1.5):
            with self.subTest(number=number):
                self.assertFalse(valid_preview_page(number))
                with self.assertRaises(ExportError):
                    preview_page(b"not a PDF", number)
        self.assertTrue(valid_preview_page(1))
        self.assertTrue(valid_preview_page(200))
