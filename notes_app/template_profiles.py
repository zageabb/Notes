"""Strict portable export-profile validation, shared by server storage and backup rehearsal."""
import base64
import json
import re

from .document_export import ExportError, parse_layout, valid_label
from .export_graphics import normalize_logo

MAX_LIBRARY_BYTES = 2 * 1024 * 1024
MAX_PROFILES = 30
VERSION = 5
LAYOUT_FIELDS = {
    "paper":"paper", "orientation":"orientation", "margin":"margin_mm",
    "header":"running_header", "numbers":"page_numbers", "profile":"profile",
    "cover":"cover", "brand":"brand", "footer":"footer", "accent":"accent",
    "tableTint":"table_tint", "font":"font", "bodySize":"body_size",
    "coverAlignment":"cover_alignment", "coverDetails":"cover_details",
    "coverStyle":"cover_style", "coverSubtitle":"cover_subtitle",
    "headerLogo":"header_logo", "headerDetails":"header_details",
    "headerAlignment":"header_alignment", "footerAlignment":"footer_alignment",
    "hideCoverChrome":"hide_cover_chrome",
}


def empty_library():
    return {"version": VERSION, "profiles": [], "defaultName": None}


def canonical_json(value):
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), allow_nan=False)


def valid_revision(value):
    return value is None or (isinstance(value, str) and re.fullmatch(r"[0-9a-f]{32}", value) is not None)


def validate_library(value):
    if (not isinstance(value, dict) or set(value) != {"version", "profiles", "defaultName"}
            or type(value["version"]) is not int or value["version"] != VERSION
            or not isinstance(value["profiles"], list) or len(value["profiles"]) > MAX_PROFILES):
        raise ExportError("Invalid server template library.")
    # Fail before decoding any raster. JSON request size is also checked by route.
    try:
        if len(canonical_json(value).encode("ascii")) > MAX_LIBRARY_BYTES:
            raise ExportError("Server template library exceeds 2 MiB.")
    except (ValueError, TypeError, RecursionError):
        raise ExportError("Invalid or oversized server template library.") from None
    names, profiles = set(), []
    for profile in value["profiles"]:
        if not isinstance(profile, dict) or set(profile) != {"name", "settings"}:
            raise ExportError("Invalid server template.")
        name, settings = profile["name"], profile["settings"]
        if not valid_label(name) or not name or name != name.strip() or name.lower() in names:
            raise ExportError("Invalid or duplicate template name.")
        names.add(name.lower())
        if (not isinstance(settings, dict) or set(settings) != set(LAYOUT_FIELDS) | {"format","graphics","logo"}
                or settings["format"] not in ("docx","pdf","html") or type(settings["graphics"]) is not bool):
            raise ExportError("Invalid server template settings.")
        parse_layout({target:settings[source] for source,target in LAYOUT_FIELDS.items()})
        logo = settings["logo"]
        if logo is not None:
            if (not isinstance(logo, dict) or set(logo) != {"base64","mime"}
                    or logo["mime"] not in ("image/png","image/jpeg") or not isinstance(logo["base64"],str)):
                raise ExportError("Invalid server template logo.")
            normalize_logo(logo["base64"])  # validates signature, actual dimensions and normalized size
            raw = base64.b64decode(logo["base64"], validate=True)
            mime = "image/png" if raw.startswith(b"\x89PNG\r\n\x1a\n") else "image/jpeg"
            if mime != logo["mime"] or base64.b64encode(raw).decode("ascii") != logo["base64"]:
                raise ExportError("Invalid template logo encoding.")
        profiles.append({"name":name,"settings":{**settings,"accent":settings["accent"].upper(),"tableTint":settings["tableTint"].upper()}})
    default = value["defaultName"]
    if default is not None and (not isinstance(default, str) or not any(p["name"] == default for p in profiles)):
        raise ExportError("Unknown default template.")
    return {"version":VERSION,"profiles":profiles,"defaultName":default}
