"""Bounded, transient raster assets for saved-document exports.

Never accept executable SVG/HTML, file paths or external URLs from the browser.
"""
from __future__ import annotations

import base64
import hashlib
import json
import re
from dataclasses import dataclass

from .document_export import ExportError, Node, model, language, inline_equation

MAX_ASSETS = 16
MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_TOTAL_BYTES = 12 * 1024 * 1024
MAX_PIXELS = 4_000_000
MAX_LOGO_BYTES = 1024 * 1024
MAX_LOGO_EDGE = 1200


@dataclass(frozen=True)
class Raster:
    data: bytes
    width: int
    height: int


def normalize_image(data, *, png_only=False):
    """Validate dimensions before native raster decoding, then re-encode to PNG."""
    from docx.image.image import Image
    import fitz
    if not isinstance(data, bytes) or not data or len(data) > MAX_IMAGE_BYTES:
        raise ExportError("Image is empty or exceeds 4 MiB.")
    is_png = data.startswith(b"\x89PNG\r\n\x1a\n")
    is_jpeg = data.startswith(b"\xff\xd8\xff")
    if not is_png and (png_only or not is_jpeg):
        raise ExportError("Only PNG or JPEG raster images are supported.")
    try:
        header = Image.from_blob(data)
        w, h = header.px_width, header.px_height
        if not (0 < w <= 2400 and 0 < h <= 2400 and w*h <= MAX_PIXELS):
            raise ExportError("Image exceeds the 2400 px / 4 megapixel limit.")
        pix = fitz.Pixmap(data)
        if pix.width != w or pix.height != h:
            raise ExportError("Image dimensions do not match the header.")
        if pix.colorspace and pix.colorspace.n > 3:
            pix = fitz.Pixmap(fitz.csRGB, pix)
        png = pix.tobytes("png")
        if len(png) > MAX_IMAGE_BYTES:
            raise ExportError("Normalized image exceeds 4 MiB.")
        return Raster(png, w, h)
    except ExportError:
        raise
    except Exception:
        raise ExportError("Invalid raster image.") from None


def normalize_logo(encoded):
    """One explicit corporate raster, never a URL, path or executable image."""
    if not isinstance(encoded, str) or not encoded or len(encoded) > ((MAX_LOGO_BYTES+2)//3)*4:
        raise ExportError("Logo must be a PNG or JPEG up to 1 MiB.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError):
        raise ExportError("Invalid base64 logo.") from None
    if len(data) > MAX_LOGO_BYTES:
        raise ExportError("Logo exceeds 1 MiB.")
    raster = normalize_image(data)
    if max(raster.width, raster.height) > MAX_LOGO_EDGE or len(raster.data) > MAX_LOGO_BYTES:
        raise ExportError("Normalized logo exceeds 1200 px or 1 MiB.")
    return raster


def revision_token(note_id, title, content, updated_at):
    return hashlib.sha256(json.dumps([note_id, title, content, updated_at], ensure_ascii=False).encode()).hexdigest()


def candidates(root):
    # Preserve the old indexes and priority for block diagrams and attachments.
    # Inline equations consume only the remaining shared graphic slots.
    primary, inline = [], []
    def walk(n):
        if not isinstance(n, Node):
            return
        if n.tag == "pre" and language(n) in {"mermaid", "math", "latex", "tex"}:
            primary.append((n, "mermaid" if language(n) == "mermaid" else "math"))
        elif n.tag in {"pre", "code"}:
            return
        elif n.tag == "img" and re.fullmatch(r"/?attachments/[1-9][0-9]{0,15}", n.attrs.get("src", "")):
            primary.append((n, "attachment"))
        elif inline_equation(n) is not None:
            inline.append((n, "inline-math"))
        else:
            for child in n.children:
                walk(child)
    walk(root)
    return {str(index): entry for index, entry in enumerate(primary + inline)}


def manifest(content):
    nodes = candidates(model(content))
    return ([{"id": key, "kind": kind, "source": inline_equation(n) if kind == "inline-math" else n.text()}
             for key, (n, kind) in list(nodes.items())[:MAX_ASSETS] if kind != "attachment"],
            max(0, len(nodes)-MAX_ASSETS))


def attach_graphics(root, assets, load_attachment, *, reserved_bytes=0):
    """Apply browser-rendered technical blocks only at known indexes.
    Attachment bytes originate solely from the scoped server-side resolver.
    """
    if not isinstance(assets, dict) or len(assets) > MAX_ASSETS:
        raise ExportError("Invalid export graphics.")
    nodes = dict(list(candidates(root).items())[:MAX_ASSETS])
    if any(key not in nodes or nodes[key][1] == "attachment" for key in assets):
        raise ExportError("Graphic does not match a renderable saved block.")
    total = reserved_bytes
    # Re-encode all received images before using them; renderer input is not trusted.
    for key, (n, kind) in nodes.items():
        if kind == "attachment":
            try:
                data = load_attachment(int(n.attrs["src"].split("/")[-1]))
                raster = normalize_image(data) if data else None
            except (ExportError, OSError):
                raster = None  # preserve alt description if missing or unsupported
        elif key in assets:
            encoded = assets[key]
            if not isinstance(encoded, str) or len(encoded) > ((MAX_IMAGE_BYTES+2)//3)*4:
                raise ExportError("Graphic exceeds 4 MiB.")
            try:
                data = base64.b64decode(encoded, validate=True)
            except (ValueError, TypeError):
                raise ExportError("Invalid base64 graphic.") from None
            raster = normalize_image(data, png_only=True)
        else:
            raster = None
        if raster:
            total += len(raster.data)
            if total > MAX_TOTAL_BYTES:
                raise ExportError("Combined graphics exceed the 12 MiB export limit.")
            n.raster = raster
            n.raster_name = f"graphic-{key}.png"
    return root

