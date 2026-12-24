"""Strict server template validation; no Flask request or DB dependency."""
import base64
import copy
import unittest
import fitz

from notes_app.document_export import ExportError
from notes_app.template_profiles import empty_library, validate_library, canonical_json, valid_revision


def sample_library():
    return {"version":5,"defaultName":None,"profiles":[{"name":"Engineering","settings":{
        "format":"docx","paper":"a4","orientation":"portrait","margin":20,
        "header":True,"numbers":True,"graphics":True,"profile":"corporate","cover":True,
        "brand":"Engineering","footer":"Internal","accent":"234567","tableTint":"E4EDF4",
        "font":"default","bodySize":0,"coverAlignment":"left","coverDetails":True,
        "logo":None,"coverStyle":"report","coverSubtitle":"","headerLogo":True,
        "headerDetails":True,"headerAlignment":"right","footerAlignment":"center","hideCoverChrome":True,
    }}]}


def png_logo(width=80, height=30):
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0,0,width,height), False)
    pix.clear_with(90)
    return {"base64":base64.b64encode(pix.tobytes("png")).decode(),"mime":"image/png"}


class TemplateProfileTests(unittest.TestCase):
    def test_portable_roundtrip_and_actual_raster_validation(self):
        library = sample_library()
        library["profiles"][0]["settings"]["logo"] = png_logo()
        self.assertEqual(validate_library(library),library)
        self.assertEqual(validate_library(empty_library()),empty_library())
        self.assertEqual(validate_library(__import__("json").loads(canonical_json(library))),library)
        self.assertTrue(valid_revision(None))
        self.assertTrue(valid_revision("a"*32))
        self.assertFalse(valid_revision("a"*32+"\n"))

    def test_strict_and_bounded(self):
        for key,value in (("logo",{"base64":"PHN2Zy8+","mime":"image/png"}),("logo",png_logo(1201,1)),
                          ("logo",{**png_logo(),"mime":"image/jpeg"}),("margin",True),
                          ("format","exe"),("headerDetails",1),("accent","FFFFFF"),("footerAlignment","justify"),
                          ("coverSubtitle","bad\n")):
            with self.subTest(key=key):
                library=sample_library()
                library["profiles"][0]["settings"][key]=value
                with self.assertRaises(ExportError):
                    validate_library(library)
        library=sample_library()
        library["profiles"][0]["settings"]["documentId"]=1
        with self.assertRaises(ExportError):
            validate_library(library)
        library=sample_library()
        library["profiles"].append(copy.deepcopy(library["profiles"][0]))
        library["profiles"][1]["name"]="engineering"
        with self.assertRaises(ExportError):
            validate_library(library)
        library=sample_library()
        library["defaultName"]="missing"
        with self.assertRaises(ExportError):
            validate_library(library)
        library=sample_library()
        library["profiles"][0]["settings"]["logo"]={"base64":"A"*(2*1024*1024),"mime":"image/png"}
        with self.assertRaises(ExportError):
            validate_library(library)
