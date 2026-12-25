"""Bounded, opt-in scalar YAML front matter; source stays authoritative.

This is deliberately not a general YAML loader. Unsupported blocks are returned
intact for normal Markdown rendering, never partially consumed.
"""
from datetime import date
from html import escape
import json
import re
import unicodedata

FIELDS = {
    "title": "Title", "author": "Author", "subject": "Subject",
    "description": "Description", "keywords": "Keywords", "date": "Date",
    "version": "Version", "status": "Status", "reference": "Reference",
    "exportprofile": "Export profile",
}
MAX_HEADER = 4096
MAX_VALUE = 255


def scalar(raw):
    if raw.startswith('"'):
        try:
            value = json.loads(raw)
        except ValueError:
            return None
    elif raw.startswith("'"):
        if not re.fullmatch(r"'(?:[^']|'')*'", raw):
            return None
        value = raw[1:-1].replace("''", "'")
    else:
        # No collections, tags, directives, aliases, anchors, multiline
        # indicators, comments or nested mappings. Treat plain values as text.
        if raw.startswith(("[", "{", "&", "*", "!", "|", ">", "%", "@", "`", "#", "- ", "? ", ": ")) or " #" in raw or ": " in raw or raw.endswith(":"):
            return None
        value = raw
    if not isinstance(value, str) or not value.strip() or len(value) > MAX_VALUE:
        return None
    if any(unicodedata.category(c) in {"Cc", "Cs", "Zl", "Zp"} for c in value):
        return None
    return value


def valid_export_profile(value):
    """Named reference only: never a path, executable setting, or library write."""
    if not isinstance(value, str):
        return False
    scope, sep, name = value.partition(":")
    return (sep == ":" and scope in {"browser", "server"} and 1 <= len(name) <= 60
            and name.strip() == name and all(32 <= ord(c) <= 126 and c not in "{}" for c in name))


def split_front_matter(source):
    """Return (metadata, exact remaining source); reject a whole unsupported block."""
    opener = re.match(r"---\r?\n", source)
    if not opener:
        return {}, source
    fields = {}
    offset = opener.end()
    for line in source[offset:MAX_HEADER + 1].splitlines(keepends=True):
        offset += len(line)
        if offset > MAX_HEADER:
            break
        value_line = line.rstrip("\r\n")
        if value_line == "---":
            # A clipped prefix must never be mistaken for a closing delimiter.
            if offset < len(source) and not line.endswith("\n"):
                break
            if fields:
                return fields, source[offset:]
            break
        match = re.fullmatch(r"([a-z]+):[ \t]+(.+)", value_line)
        if not match:
            break
        key, raw = match.groups()
        if key not in FIELDS or key in fields:
            break
        value = scalar(raw.strip())
        if value is None:
            break
        if key == "exportprofile" and not valid_export_profile(value):
            break
        if key == "date":
            try:
                if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
                    break
                date.fromisoformat(value)
            except ValueError:
                break
        fields[key] = value
    return {}, source


def metadata_html(fields):
    fields = {key: value for key, value in fields.items() if key != "exportprofile"}
    if not fields:
        return ""
    rows = "".join(f"<tr><th>{FIELDS[key]}</th><td>{escape(value)}</td></tr>" for key, value in fields.items())
    return '<table><thead><tr><th>Document property</th><th>Value</th></tr></thead><tbody>' + rows + "</tbody></table>\n"


def markdown_with_title(title, source):
    fields, body = split_front_matter(source)
    if fields:
        prefix = source[:len(source) - len(body)]
        separator = "" if prefix.endswith("\n") else "\n"
        return f"{prefix}{separator}\n# {title}\n\n{body}\n"
    return f"# {title}\n\n{source}\n"
