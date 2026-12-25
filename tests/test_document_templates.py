"""Server validator accepts only bounded Markdown content structures."""
import unittest
from notes_app.document_templates import canonical_json, empty_library, validate_library


def library(name="My report", source="# {{title}}"):
    return {"version": 1, "templates": [{"name": name, "source": source}]}


class DocumentTemplateTests(unittest.TestCase):
    def test_content_library_roundtrip(self):
        data = library("Résumé", "# {{title}}\n\n~~~python\nprint('not executed')\n~~~")
        assert validate_library(data) == data
        assert validate_library(empty_library()) == empty_library()
        assert "Résumé" in canonical_json(data)


    def test_invalid_document_templates(self):
        for value in [
            None, {"version": True, "templates": []},
            {"version": 5, "profiles": [], "defaultName": None},
            library("technical REPORT"), library(" leading"), library("line\nbreak"),
            library("x"*81), library("😀"*41), library(source=""), library(source="\x00"),
            library(source="x"*40961), library(source="é"*20481),
            library(source=" ".join("{{f%d}}" % i for i in range(16))),
            {"version":1,"templates":[{"name":"duplicate","source":"a"},{"name":"DUPLICATE","source":"b"}]},
            {"version":1,"templates":[{"name":str(i),"source":"x"*40960} for i in range(7)]},
            {"version":1,"templates":[{"name":str(i),"source":"x"} for i in range(21)]},
            {"version":1,"templates":[{"name":"extra","source":"x","script":"anything"}]},
            library(source="\ud800"), library("\ufeffname"),
        ]:
            with self.subTest(value=type(value)), self.assertRaises(ValueError):
                validate_library(value)
