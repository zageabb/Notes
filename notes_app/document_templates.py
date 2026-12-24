"""Validate the private Markdown content-template library without executing it."""
import json
import re

MAX_LIBRARY_BYTES = 256 * 1024
MAX_SOURCE_BYTES = 40 * 1024
BUILTIN_NAMES = {"technical report", "work procedure", "meeting minutes", "project status"}
TOKEN = re.compile(r"\{\{([a-z][a-z0-9_]{0,31})\}\}")
JS_WHITESPACE = "\u0009\u000a\u000b\u000c\u000d\u0020\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
UNSAFE_NAME = re.compile(r"[\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]")


def empty_library():
    return {"version": 1, "templates": []}


def canonical_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def validate_library(value):
    if (not isinstance(value, dict) or set(value) != {"version", "templates"}
            or type(value["version"]) is not int or value["version"] != 1
            or not isinstance(value["templates"], list) or len(value["templates"]) > 20):
        raise ValueError("Invalid document template library.")
    names, result = set(BUILTIN_NAMES), []
    for entry in value["templates"]:
        if not isinstance(entry, dict) or set(entry) != {"name", "source"}:
            raise ValueError("Invalid document template.")
        name, source = entry["name"], entry["source"]
        if (not isinstance(name, str) or not name or name.strip(JS_WHITESPACE) != name or UNSAFE_NAME.search(name)
                or len(name.encode("utf-16-le")) > 160 or name.lower() in names):
            raise ValueError("Invalid or duplicate document template name.")
        if (not isinstance(source, str) or not source.strip(JS_WHITESPACE) or "\x00" in source
                or len(source.encode("utf-8")) > MAX_SOURCE_BYTES):
            raise ValueError("Invalid document template source.")
        if len({"title", *TOKEN.findall(source)}) > 16:
            raise ValueError("Too many document template fields.")
        names.add(name.lower())
        result.append({"name": name, "source": source})
    library = {"version": 1, "templates": result}
    if len(canonical_json(library).encode("utf-8")) > MAX_LIBRARY_BYTES:
        raise ValueError("Document templates exceed 256 KiB.")
    return library
