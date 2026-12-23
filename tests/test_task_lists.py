"""Exercise task-marker tree processing and real export engines on fixtures."""
from io import BytesIO
import unittest
from xml.etree.ElementTree import fromstring

import fitz
from docx import Document

from notes_app.task_lists import mark_task_items
from notes_app.document_export import Node, html_document, word_document, pdf_document


class TaskListTests(unittest.TestCase):
    def test_tight_loose_nested_and_literal_markup(self):
        root = fromstring(r"""<div>
          <ul><li>[ ] **open**<ul><li>[X] nested</li></ul></li>
            <li><p>[x] loose item</p><p>second paragraph</p></li>
            <li>ordinary [x] prose</li><li>\[x] escaped</li>
            <li>`[x] code`</li><li>[x]without separator</li>
          </ul>
          <ol><li>[x] ordered</li><li>[?] unknown</li></ol>
          <p>[x] standalone</p><pre><code>- [x] literal</code></pre>
        </div>""")
        mark_task_items(root)
        markers = root.findall(".//span")
        self.assertEqual([n.text for n in markers], ["[ ]", "[X]", "[x]", "[x]"])
        self.assertEqual([n.tail for n in markers], [" **open**", " nested", " loose item", " ordered"])
        self.assertTrue(all(n.get("class") == "notes-task-marker" for n in markers))
        self.assertEqual(root.find(".//pre/code").text, "- [x] literal")
        self.assertEqual(root.find("p").text, "[x] standalone")
        # Processing repeatedly does not create duplicate markers.
        mark_task_items(root)
        self.assertEqual(len(root.findall(".//span")), 4)

    def test_export_retains_task_state_as_editable_text(self):
        def item(marker, label):
            return Node("li", children=[Node("span", {"class": "notes-task-marker"}, [marker]), " " + label])
        root = Node("div", children=[Node("ul", children=[item("[ ]", "Inspect panel"), item("[X]", "Record result")])])
        html = html_document("Fixture", root).decode()
        self.assertIn('<span class="notes-task-marker">[ ]</span> Inspect panel', html)
        self.assertIn('<span class="notes-task-marker">[X]</span> Record result', html)
        self.assertNotIn("<input", html)
        doc = Document(BytesIO(word_document("Fixture", root)))
        self.assertTrue(any("[ ] Inspect panel" in p.text for p in doc.paragraphs))
        self.assertTrue(any("[X] Record result" in p.text for p in doc.paragraphs))
        with fitz.open(stream=pdf_document("Fixture", root), filetype="pdf") as pdf:
            text = " ".join(p.get_text() for p in pdf)
            self.assertIn("[ ] Inspect panel", text)
            self.assertIn("[X] Record result", text)
