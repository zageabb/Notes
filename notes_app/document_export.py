"""Offline, read-only exports using the existing Markdown/Office/PDF dependencies.

No external resources or executable markup are passed to the PDF or Word engines.
The saved Markdown remains authoritative; unsupported diagrams retain labelled source.
"""
from __future__ import annotations

from collections import Counter
import base64
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
from io import BytesIO
import re
import textwrap
import unicodedata

import bleach

from .services import render_markdown
from .document_metadata import split_front_matter
from .inline_math import inline_tex
from .callouts import CALLOUTS, callout_attribute
from .document_layout import (TOC_CLASS, BREAK_CLASS, HEADING_ATTR, ENTRY_CLASS,
                              layout_attribute, heading_attribute, heading_key, toc_span_attribute)

MAX_SOURCE = 512 * 1024
MAX_NODES = 20000
MAX_PAGES = 200
FORMATS = {
    "html": "text/html",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}
GRAPHIC_NOTICE = "Export: rendered graphics are embedded where available; unsupported diagrams/equations retain source and unavailable images use text descriptions. Original Markdown is available separately."
NOTICE = "Export: diagrams and equations are retained as source; images are represented by text. The original Markdown is available separately."
TAGS = set("p pre code h1 h2 h3 h4 h5 h6 table thead tbody tr th td hr br blockquote ul ol li img a strong b em i div span del dl dt dd sup sub u mark details summary".split())
VOID = {"br", "hr", "img"}


class ExportError(ValueError):
    pass


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)
    raster: object = None
    raster_name: str = ""

    def text(self):
        return "".join(c.text() if isinstance(c, Node) else c for c in self.children)


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("div")
        self.stack = [self.root]
        self.count = 0

    def handle_starttag(self, tag, attrs):
        self.count += 1
        if self.count > MAX_NODES or len(self.stack) > 32:
            raise ExportError("Document is too complex for formatted export. Use Markdown export.")
        n = Node(tag, dict(attrs))
        self.stack[-1].children.append(n)
        if tag not in VOID:
            self.stack.append(n)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack)-1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                return

    def handle_data(self, data):
        self.stack[-1].children.append(data)


def model(content):
    if len(content.encode("utf-8")) > MAX_SOURCE:
        raise ExportError("Saved document exceeds the 512 KiB formatted export limit. Use Markdown export.")
    # The second sanitizer retains only the known code, equation, task marker and callout classes,
    # not arbitrary span classes, style, data URLs or arbitrary attributes.
    # Image source is kept only for exact local attachment recognition; no arbitrary source is passed to any rendering engine.
    text = bleach.clean(render_markdown(content), tags=TAGS,
                        attributes={"a": ["href"], "img": ["alt", "src"], "code": ["class"],
                                    "td": ["align"], "th": ["align"], "blockquote": callout_attribute, "div": layout_attribute,
                                    "span": lambda tag, name, value: (name == "class" and value in {"notes-inline-equation", "notes-task-marker"}) or toc_span_attribute(tag, name, value),
                                    **{f"h{i}": heading_attribute for i in range(1, 7)}},
                        protocols={"http", "https", "mailto"}, strip=True)
    parser = Tree()
    parser.feed(text)
    parser.close()
    return parser.root


def language(n):
    code = next((c for c in n.children if isinstance(c, Node) and c.tag == "code"), None)
    language = code.attrs.get("class", "").removeprefix("language-") if code else ""
    language = language if re.fullmatch(r"[\w+.-]{1,40}", language) else "text"
    return language


def label(n):
    lang = language(n)
    return f"{lang} source" if lang in {"mermaid", "math", "dot", "graphviz", "latex", "tex"} else f"Code ({lang})"


def target(n):
    href = n.attrs.get("href", "")
    return href if re.match(r"^(https?://|mailto:)", href, re.I) else ""


# Fixed, offline export profiles. No uploaded templates or executable CSS.
PROFILES = {
    "standard": ("183C5A", "E4EDF4", 11),
    "corporate": ("174D55", "DCEDEA", 11),
    "technical": ("30343B", "E8EAED", 10),
}


FONT_CHOICES = {
    "default": (None, None),
    "sans": ("sans-serif", "Arial"),
    "serif": ("serif", "Times New Roman"),
    "mono": ("monospace", "Courier New"),
}


def colour_contrast(a, b):
    def luminance(value):
        channels = [int(value[i:i+2], 16)/255 for i in (0, 2, 4)]
        linear = [c/12.92 if c <= 0.04045 else ((c+0.055)/1.055)**2.4 for c in channels]
        return sum(c*w for c, w in zip(linear, (0.2126, 0.7152, 0.0722)))
    light, dark = sorted((luminance(a), luminance(b)), reverse=True)
    return (light+0.05)/(dark+0.05)


def valid_colour(value, against):
    return isinstance(value, str) and (value == "" or (
        re.fullmatch(r"[0-9A-Fa-f]{6}", value) is not None and colour_contrast(value, against) >= 4.5))


def valid_label(value):
    # Shared printable text subset keeps PDF built-in footer fonts reliable.
    return isinstance(value, str) and len(value) <= 60 and all(32 <= ord(c) <= 126 for c in value)


@dataclass(frozen=True)
class Layout:
    paper: str = "a4"
    orientation: str = "portrait"
    margin_mm: int = 20
    running_header: bool = False
    page_numbers: bool = False
    profile: str = "standard"
    cover: bool = False
    brand: str = ""
    footer: str = ""
    accent: str = ""
    table_tint: str = ""
    font: str = "default"
    body_size: int = 0
    cover_alignment: str = "left"
    cover_details: bool = False
    cover_style: str = "classic"
    cover_subtitle: str = ""
    header_logo: bool = False
    header_details: bool = False
    header_alignment: str = "left"
    footer_alignment: str = "split"
    hide_cover_chrome: bool = False

    @property
    def appearance(self):
        accent, tint, size = PROFILES[self.profile]
        return self.accent.upper() or accent, self.table_tint.upper() or tint, self.body_size or size

    @property
    def dimensions(self):
        w, h = (210, 297) if self.paper == "a4" else (215.9, 279.4)
        return (h, w) if self.orientation == "landscape" else (w, h)


def parse_layout(value):
    if not isinstance(value, dict) or set(value) - {"paper", "orientation", "margin_mm", "running_header", "page_numbers", "profile", "cover", "brand", "footer", "accent", "table_tint", "font", "body_size", "cover_alignment", "cover_details", "cover_style", "cover_subtitle", "header_logo", "header_details", "header_alignment", "footer_alignment", "hide_cover_chrome"}:
        raise ExportError("Invalid export layout.")
    result = Layout(**value)
    if (result.paper not in ("a4", "letter") or result.orientation not in ("portrait", "landscape")
            or type(result.margin_mm) is not int or result.margin_mm not in (15, 20, 25)
            or type(result.running_header) is not bool or type(result.page_numbers) is not bool
            or not isinstance(result.profile, str) or result.profile not in PROFILES
            or type(result.cover) is not bool or not valid_label(result.brand) or not valid_label(result.footer)
            or not valid_colour(result.accent, "FFFFFF") or not valid_colour(result.table_tint, "182536")
            or not isinstance(result.font, str) or result.font not in FONT_CHOICES
            or type(result.body_size) is not int or result.body_size not in (0, 9, 10, 11, 12, 13, 14)
            or result.cover_alignment not in ("left", "center") or type(result.cover_details) is not bool
            or result.cover_style not in ("classic", "compact", "report") or not valid_label(result.cover_subtitle)
            or type(result.header_logo) is not bool or type(result.header_details) is not bool or type(result.hide_cover_chrome) is not bool
            or result.header_alignment not in ("left", "center", "right")
            or result.footer_alignment not in ("split", "center", "right")):
        raise ExportError("Invalid export layout.")
    return result


def inline_equation(n):
    """Only a text-only, explicitly delimited equation span is renderable."""
    if n.tag != "span" or n.attrs.get("class") != "notes-inline-equation" or not all(isinstance(c, str) for c in n.children):
        return None
    return inline_tex(n.text())


def graphic_caption(n):
    if inline_equation(n) is not None:
        return n.text()
    return (n.attrs.get("alt") or "Image") if n.tag == "img" else language(n) + " diagram" if language(n) == "mermaid" else "Equation"


def graphic_size(n, layout):
    w, h = layout.dimensions
    max_w, max_h = (w-2*layout.margin_mm)*72/25.4, (h-2*layout.margin_mm)*72/25.4*0.70
    if inline_equation(n) is not None:
        # The local renderer uses 24 px TeX with up to 2x supersampling.
        # Keep inline equations close to the normal 11 pt body size; bound
        # tall and very wide equations without enlarging low-resolution art.
        scale = min(0.25, min(max_w * 0.5, 160) / n.raster.width, 32 / n.raster.height)
    else:
        scale = min(max_w/n.raster.width, max_h/n.raster.height, 0.75)
    return n.raster.width*scale, n.raster.height*scale


def is_page_break(n):
    # Exact known marker only; a raw HTML lookalike with actual content must
    # not discard that content or unexpectedly introduce a page break.
    return (n.tag == "div" and n.attrs.get("class") == BREAK_CLASS
            and all(isinstance(c, str) for c in n.children)
            and n.text().strip() == "Page break")


def html_toc_links(root):
    """Bind only unique root headings and text-only entries in the root TOC.
    Keys are local to the exported document; never preserve user HTML IDs.
    """
    headings = {}
    for node in root.children:
        if isinstance(node, Node) and re.fullmatch(r"h[1-6]", node.tag):
            key = heading_key(node.attrs.get(HEADING_ATTR))
            if key is not None:
                headings[key] = node if key not in headings else None
    toc = next((n for n in root.children if isinstance(n, Node) and n.tag == "div"
                and n.attrs.get("class") == TOC_CLASS), None)
    links = {}
    def scan(node):
        if not isinstance(node, Node):
            return
        if node.tag == "span" and node.attrs.get("class") == ENTRY_CLASS and all(isinstance(c, str) for c in node.children):
            key = heading_key(node.attrs.get(HEADING_ATTR))
            heading = headings.get(key)
            if heading is not None:
                anchor = "notes-heading-" + key
                links[id(heading)] = anchor
                links[id(node)] = anchor
        elif node.tag in {"div", "ul", "li"}:
            for child in node.children:
                scan(child)
    if toc is not None:
        scan(toc)
    return links


def html_node(n, pdf=False, layout=Layout(), toc_links=None):
    if isinstance(n, str):
        # MuPDF can clip otherwise unbreakable tokens. Insert visible line-break
        # opportunities for long tokens in PDF only; HTML/Word retain the source.
        if pdf:
            n = re.sub(r"\S{61,}", lambda m: " ".join(textwrap.wrap(m.group(), 60, break_on_hyphens=False)), n)
        return escape(n)
    if is_page_break(n):
        return '<div class="notes-page-break"></div>'
    if n.raster:
        src = n.raster_name if pdf else "data:image/png;base64," + base64.b64encode(n.raster.data).decode("ascii")
        w, h = graphic_size(n, layout)
        caption = escape(graphic_caption(n))
        # fixed dimensions on PDF ensure graphics never exceed the content box
        # HTML uses responsive sizing and the same maximum physical width.
        image = f'<img src="{src}" alt="{escape(graphic_caption(n), quote=True)}" style="width:{w:.2f}pt;height:{h:.2f}pt;max-width:100%">'
        if inline_equation(n) is not None:
            return image  # no visible block caption within prose
        return image + f'<span class="source-label"> {caption} </span>'
    if n.tag == "img":
        return escape("[Image: " + (n.attrs.get("alt") or "no description") + "]")
    if n.tag == "pre":
        raw = n.text()
        if pdf:
            raw = "\n".join("\n".join(textwrap.wrap(line, 76, expand_tabs=True,
                replace_whitespace=False, drop_whitespace=False, break_on_hyphens=False)) or ""
                for line in raw.split("\n"))
        return f'<p class="source-label">{escape(label(n))}</p><pre>{escape(raw)}</pre>'
    body = "".join(html_node(c, pdf, layout, toc_links) for c in n.children)
    anchor = (toc_links or {}).get(id(n))
    if n.tag == "span" and anchor:
        return f'<a href="#{anchor}">{body}</a>'
    # Formatted output is always expanded. Never pass a native disclosure
    # element or its open state to a static HTML/PDF rendering engine.
    if n.tag == "details":
        return f'<div class="notes-expanded-section">{body}</div>'
    if n.tag == "summary":
        return f'<p class="notes-expanded-summary"><strong>{body}</strong></p>'
    if n.tag == "a":
        href = target(n)
        if href:
            return body + " (" + escape(href) + ")" if pdf else f'<a href="{escape(href, quote=True)}">{body}</a>'
        return body
    align = n.attrs.get("align")
    attr = f' align="{align}"' if n.tag in {"th", "td"} and align in {"left", "center", "right"} else ""
    if n.tag in VOID:
        return f"<{n.tag}>"
    if anchor and re.fullmatch(r"h[1-6]", n.tag):
        attr = f' id="{anchor}"'
    if n.tag == "span" and n.attrs.get("class") == "notes-task-marker":
        attr = ' class="notes-task-marker"'
    if n.tag == "div" and n.attrs.get("class") == TOC_CLASS:
        attr = ' class="notes-generated-toc"'
    if n.tag == "blockquote" and n.attrs.get("class") in CALLOUTS:
        attr = f' class="{n.attrs["class"]}"'
    return f"<{n.tag}{attr}>{body}</{n.tag}>"


CSS = """
body {font-family:sans-serif;color:#182536;font-size:11pt;line-height:1.45}
h1,h2,h3,h4,h5,h6 {color:#183c5a; page-break-after:avoid}
table {border-collapse:collapse;width:100%;margin:0.8em 0}
th,td {border:1px solid #aebdca;padding:5px;vertical-align:top;overflow-wrap:anywhere}
th {background:#e4edf4;text-align:left}
pre {font-family:monospace;font-size:9pt;background:#eff3f7;padding:8px;white-space:pre-wrap;overflow-wrap:anywhere}
code {font-family:monospace}
del {text-decoration:line-through}
sup {vertical-align:super;font-size:75%}
sub {vertical-align:sub;font-size:75%}
u {text-decoration:underline}
mark {background-color:#fff19e;color:#182536}
.notes-task-marker {font-weight:bold;font-family:monospace;white-space:nowrap}
dt {font-weight:bold}
dd {margin-left:1.5em;margin-bottom:0.5em}
blockquote {border-left:3px solid #9ab0c1;margin-left:0;padding-left:12px}
.notes-callout-note,.notes-callout-tip,.notes-callout-important,.notes-callout-warning,.notes-callout-caution {padding:8px 12px;margin:10px 0;background:#f4f6f9}
.notes-callout-note {border-color:#245b92}
.notes-callout-tip {border-color:#237243}
.notes-callout-important {border-color:#7149a0}
.notes-callout-warning {border-color:#965b09}
.notes-callout-caution {border-color:#a63232}
.notes-callout-note > p:first-child {color:#245b92}
.notes-callout-tip > p:first-child {color:#237243}
.notes-callout-important > p:first-child {color:#7149a0}
.notes-callout-warning > p:first-child {color:#965b09}
.notes-callout-caution > p:first-child {color:#a63232}
.notes-expanded-section {border-left:2px solid #aebdca;padding:4px 10px;margin:8px 0}
.notes-expanded-summary {font-weight:bold;color:#183c5a;page-break-after:avoid}
.notes-generated-toc {border-left:2px solid #aebdca;padding-left:10px}
.notes-page-break {page-break-before:always;break-before:page}
.notice,.source-label {font-size:9pt;color:#425569}
a {color:#235e89}
"""


# Fixed cover variants, never raw user CSS. Values are in points.
COVER_STYLES = {"classic": (45, 24, None), "compact": (8, 12, 18), "report": (24, 24, 30)}


def profile_css(layout):
    accent, tint, size = layout.appearance
    family, _ = FONT_CHOICES[layout.font]
    font_css = f";font-family:{family}" if family else ""
    padding, bottom, title_size = COVER_STYLES[layout.cover_style]
    cover_title_css = f".notes-export-cover h1{{font-size:{title_size}pt}}" if title_size else ""
    if layout.cover_style == "report":
        cover_title_css += f".notes-export-cover h1{{border-bottom:2pt solid #{accent};padding-bottom:8pt}}"
    return (f"body{{font-size:{size}pt{font_css}}}h1,h2,h3,h4,h5,h6{{color:#{accent}}}"
            f"th{{background:#{tint}}}.notes-export-brand{{color:#{accent};font-weight:bold}}"
            f".notes-export-cover{{padding-top:{padding}pt;padding-bottom:{bottom}pt;text-align:{layout.cover_alignment}}}"
            f"{cover_title_css}.notes-cover-subtitle{{color:#{accent};font-weight:bold}}"
            ".notes-export-footer{font-size:9pt;border-top:1px solid #aebdca;padding-top:8pt}")


def logo_size(logo):
    scale = min(0.75, 120 / logo.width, 60 / logo.height)
    return logo.width * scale, logo.height * scale


def cover_summary(layout, metadata):
    if not layout.cover or not layout.cover_details or not metadata:
        return []
    labels = {"subject": "Subject", "author": "Author", "date": "Date", "version": "Version", "status": "Status"}
    return [f"{label}: {metadata[key][:80]}" + ("…" if len(metadata[key]) > 80 else "")
            for key, label in labels.items() if key in metadata]


def export_heading(title, layout, metadata=None, logo=None, pdf=False):
    brand = f'<p class="notes-export-brand">{escape(layout.brand)}</p>' if layout.brand else ""
    heading = f"<h1>{escape(title)}</h1>"
    logo_html = ""
    if logo:
        src = "corporate-logo.png" if pdf else "data:image/png;base64," + base64.b64encode(logo.data).decode("ascii")
        w, h = logo_size(logo)
        logo_html = f'<p><img src="{src}" alt="Corporate logo" style="width:{w:.2f}pt;height:{h:.2f}pt"></p>'
    if layout.cover:
        summary = "".join(f"<p>{escape(line)}</p>" for line in cover_summary(layout, metadata))
        subtitle = f'<p class="notes-cover-subtitle">{escape(layout.cover_subtitle)}</p>' if layout.cover_subtitle else ""
        return f'<div class="notes-export-cover">{logo_html}{brand}{heading}{subtitle}{summary}</div><div class="notes-page-break"></div>'
    return logo_html + brand + heading


def html_document(title, root, layout=Layout(), enhanced=False, metadata=None, logo=None):
    meta = "".join(f'<meta name="{key}" content="{escape(value, quote=True)}">' for key, value in (metadata or {}).items())
    footer = f'<p class="notes-export-footer">{escape(layout.footer)}</p>' if layout.footer else ""
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; img-src data:; base-uri \'none\'; form-action \'none\'">'
            f'{meta}<title>{escape(title)}</title><style>{CSS}{profile_css(layout)}body{{max-width:900px;margin:32px auto;padding:0 24px}}img{{object-fit:contain;vertical-align:middle}}'
            f'@page{{size:{layout.paper} {layout.orientation};margin:{layout.margin_mm}mm}}'
            '@media print{body{margin:0;padding:0}}</style></head><body>'
            f'{export_heading(title, layout, metadata, logo)}<p class="notice">{GRAPHIC_NOTICE if enhanced else NOTICE}</p>{html_node(root, layout=layout, toc_links=html_toc_links(root))}{footer}</body></html>').encode()


def rows_of(n):
    rows = []
    def scan(node):
        if node.tag == "tr":
            rows.append([c for c in node.children if isinstance(c, Node) and c.tag in {"th", "td"}])
        elif node.tag in {"table", "thead", "tbody"}:
            for c in node.children:
                if isinstance(c, Node):
                    scan(c)
    scan(n)
    return rows


def running_summary(metadata):
    """Short document-specific labels; complete values remain in the source/body."""
    metadata = metadata or {}
    def short(value, limit):
        return value if len(value) <= limit else value[:limit-3] + "..."
    return " | ".join(f"{label}: {short(metadata[key], limit)}"
                      for key, label, limit in (("reference", "Ref", 18), ("version", "Rev", 10), ("status", "Status", 10))
                      if key in metadata)


def header_logo_size(logo):
    scale = min(0.75, 60 / logo.width, 14 / logo.height)
    return logo.width * scale, logo.height * scale


def running_title(title, with_logo=False):
    limit = 42 if with_logo else 55
    return title if len(title) <= limit else title[:limit-3] + "..."


def word_document(title, root, layout=Layout(), enhanced=False, metadata=None, logo=None):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_COLOR_INDEX, WD_TAB_ALIGNMENT
    from docx.enum.section import WD_ORIENT
    from docx.shared import Mm, Pt, RGBColor
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    doc = Document()
    if metadata:
        props = doc.core_properties
        props.title = metadata.get("title", title)
        for key, prop in {"author": "author", "subject": "subject", "description": "comments",
                          "keywords": "keywords", "version": "version", "status": "content_status"}.items():
            if key in metadata:
                setattr(props, prop, metadata[key])
    section = doc.sections[0]
    section.orientation = WD_ORIENT.LANDSCAPE if layout.orientation == "landscape" else WD_ORIENT.PORTRAIT
    section.page_width, section.page_height = map(Mm, layout.dimensions)
    section.left_margin = section.right_margin = Mm(layout.margin_mm)
    section.top_margin = section.bottom_margin = Mm(layout.margin_mm)
    doc.styles["Normal"].font.name = "Calibri"
    accent, tint, size = layout.appearance
    doc.styles["Normal"].font.size = Pt(size)
    _, word_font = FONT_CHOICES[layout.font]
    if word_font:
        doc.styles["Normal"].font.name = word_font
    for name in ["Title"] + [f"Heading {i}" for i in range(1, 10)]:
        if layout.profile != "standard" or layout.accent:
            doc.styles[name].font.color.rgb = RGBColor.from_string(accent)
        if word_font:
            style = doc.styles[name]
            style.font.name = word_font
            # Explicit choice wins over template theme font, not over code runs.
            fonts = style.element.rPr.rFonts
            for attr in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme", "csTheme"):
                fonts.attrib.pop(qn("w:"+attr), None)
    cover_padding, _, cover_title_size = COVER_STYLES[layout.cover_style]
    if logo:
        p = doc.add_paragraph()
        w, h = logo_size(logo)
        image = p.add_run().add_picture(BytesIO(logo.data), width=Pt(w), height=Pt(h))
        image._inline.docPr.set("descr", "Corporate logo")
        if layout.cover:
            p.paragraph_format.space_before = Pt(cover_padding)
            if layout.cover_alignment == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    if layout.brand:
        p = doc.add_paragraph()
        run = p.add_run(layout.brand)
        run.bold = True
        run.font.color.rgb = RGBColor.from_string(accent)
        if layout.cover:
            if not logo:
                p.paragraph_format.space_before = Pt(cover_padding)
            if layout.cover_alignment == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_heading(title, 0)
    if layout.cover:
        if layout.cover_alignment == "center":
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        if not layout.brand and not logo:
            p.paragraph_format.space_before = Pt(cover_padding)
        if cover_title_size:
            for run in p.runs:
                run.font.size = Pt(cover_title_size)
                run.font.color.rgb = RGBColor.from_string(accent)
        if layout.cover_style == "report":
            borders = OxmlElement("w:pBdr")
            border = OxmlElement("w:bottom")
            for attr, value in {"val":"single", "sz":"16", "space":"8", "color":accent}.items():
                border.set(qn("w:"+attr), value)
            borders.append(border)
            p._p.get_or_add_pPr().insert_element_before(borders, "w:shd", "w:tabs", "w:spacing", "w:ind", "w:contextualSpacing", "w:jc", "w:rPr", "w:sectPr", "w:pPrChange")
        if layout.cover_subtitle:
            p = doc.add_paragraph()
            run = p.add_run(layout.cover_subtitle)
            run.bold = True
            run.font.color.rgb = RGBColor.from_string(accent)
            if layout.cover_alignment == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for line in cover_summary(layout, metadata):
            p = doc.add_paragraph(line)
            if layout.cover_alignment == "center":
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        doc.add_page_break()
    doc.add_paragraph(GRAPHIC_NOTICE if enhanced else NOTICE, style="Caption")
    advanced_header = layout.header_logo or layout.header_details or layout.header_alignment != "left"
    header_logo = logo if layout.header_logo else None
    details = running_summary(metadata) if layout.header_details else ""
    alignments = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT}
    if layout.hide_cover_chrome and layout.cover:
        section.different_first_page_header_footer = True
    if advanced_header and (layout.running_header or header_logo or details):
        section.header_distance = Mm(3)
        p = section.header.paragraphs[0]
        p.alignment = alignments[layout.header_alignment]
        p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = Pt(17 if header_logo else 10)
        if header_logo:
            w, h = header_logo_size(header_logo)
            picture = p.add_run().add_picture(BytesIO(header_logo.data), width=Pt(w), height=Pt(h))
            picture._inline.docPr.set("descr", "Corporate header logo")
        if layout.running_header:
            run = p.add_run(("  " if header_logo else "") + running_title(title, bool(header_logo)))
            run.font.size = Pt(8)
        if details:
            if layout.running_header or header_logo:
                p = section.header.add_paragraph()
            p.alignment = alignments[layout.header_alignment]
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = Pt(10)
            run = p.add_run(details)
            run.font.size = Pt(8)
    elif layout.running_header:
        section.header.paragraphs[0].text = title
    if layout.page_numbers or layout.footer:
        p = section.footer.paragraphs[0]
        if layout.footer_alignment != "split":
            p.alignment = alignments[layout.footer_alignment]
            doc.styles["Footer"].font.size = Pt(7)
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(0)
        if layout.footer:
            run = p.add_run(layout.footer)
            run.font.size = Pt(7 if layout.footer_alignment != "split" else 8)
        if layout.page_numbers:
            if layout.footer:
                if layout.footer_alignment == "split":
                    p.paragraph_format.tab_stops.add_tab_stop(section.page_width - section.left_margin - section.right_margin, WD_TAB_ALIGNMENT.RIGHT)
                    p.add_run("\t")
                else:
                    p.add_run(" | ").font.size = Pt(7)
            elif layout.footer_alignment == "split":
                p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.add_run("Page ").font.size = Pt(7 if layout.footer_alignment != "split" else 8)
            field = OxmlElement("w:fldSimple")
            field.set(qn("w:instr"), "PAGE")
            p._p.append(field)

    toc_links = html_toc_links(root)
    toc = next((n for n in root.children if isinstance(n, Node) and n.tag == "div"
                and n.attrs.get("class") == TOC_CLASS), None)

    def bookmark_name(anchor):
        return anchor.replace("-", "_")

    def field_run(kind, instruction=None):
        run = OxmlElement("w:r")
        if instruction is None:
            field = OxmlElement("w:fldChar")
            field.set(qn("w:fldCharType"), kind)
        else:
            field = OxmlElement("w:instrText")
            field.set(qn("xml:space"), "preserve")
            field.text = instruction
        run.append(field)
        return run

    def wrap_toc_field(paragraphs):
        # Keep current contents visible before Word performs pagination.
        # Manual Update Field recalculates entries and page numbers using
        # the editable native Heading styles (including later edits).
        if not paragraphs:
            return
        first = paragraphs[0]._p
        at = 1 if first.pPr is not None else 0
        for run in (field_run("begin"), field_run(None, r' TOC \o "1-6" \h \z '), field_run("separate")):
            first.insert(at, run)
            at += 1
        paragraphs[-1]._p.append(field_run("end"))

    def picture(p, n):
        w, h = graphic_size(n, layout)
        shape = p.add_run().add_picture(BytesIO(n.raster.data), width=Pt(w), height=Pt(h))
        if inline_equation(n) is not None:
            shape._inline.docPr.set("descr", n.text())
        else:
            p.add_run(" " + graphic_caption(n))

    def inline(p, item, bold=False, italic=False, mono=False, strike=False, vertical=None, underline=False, highlight=False):
        if isinstance(item, str):
            r = p.add_run(item)
            r.bold, r.italic = bold or None, italic or None
            r.font.strike = strike or None
            r.underline = underline or None
            if highlight:
                r.font.highlight_color = WD_COLOR_INDEX.YELLOW
            if vertical == "sup":
                r.font.superscript = True
            elif vertical == "sub":
                r.font.subscript = True
            if mono:
                r.font.name = "Courier New"
                r.font.size = Pt(9)
            return
        anchor = toc_links.get(id(item))
        if item.tag == "span" and anchor:
            hyperlink = OxmlElement("w:hyperlink")
            hyperlink.set(qn("w:anchor"), bookmark_name(anchor))
            run = OxmlElement("w:r")
            props = OxmlElement("w:rPr")
            color = OxmlElement("w:color")
            color.set(qn("w:val"), "0563C1")
            props.append(color)
            underline_el = OxmlElement("w:u")
            underline_el.set(qn("w:val"), "single")
            props.append(underline_el)
            run.append(props)
            text_el = OxmlElement("w:t")
            text_el.set(qn("xml:space"), "preserve")
            text_el.text = item.text()
            run.append(text_el)
            hyperlink.append(run)
            p._p.append(hyperlink)
        elif item.raster:
            picture(p, item)
        elif item.tag == "br":
            p.add_run().add_break()
        elif item.tag == "img":
            inline(p, "[Image: " + (item.attrs.get("alt") or "no description") + "]", bold, italic, mono, strike, vertical, underline, highlight)
        else:
            formatting = (
                bold or item.tag in {"strong", "b"},
                italic or item.tag in {"em", "i"},
                mono or item.tag == "code",
                strike or item.tag == "del",
                item.tag if item.tag in {"sup", "sub"} else vertical,
                underline or item.tag == "u",
                highlight or item.tag == "mark",
            )
            for c in item.children:
                inline(p, c, *formatting)
            if item.tag == "a" and target(item):
                inline(p, " (" + target(item) + ")", *formatting)

    def block(n, depth=0):
        if isinstance(n, str):
            if n.strip():
                doc.add_paragraph(n.strip())
            return
        if is_page_break(n):
            doc.add_page_break()
        elif n.raster:
            picture(doc.add_paragraph(), n)
        elif n.tag == "summary":
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Mm(5 * depth)
            p.paragraph_format.keep_with_next = True
            inline(p, n, bold=True)
        elif n is toc and toc_links:
            # The label and truncation notice stay outside the field.
            for c in n.children:
                if isinstance(c, Node) and c.tag == "ul":
                    before = len(doc.paragraphs)
                    block(c, depth)
                    wrap_toc_field(doc.paragraphs[before:])
                else:
                    block(c, depth)
        elif n.tag in {"div", "blockquote", "dl", "details"}:
            callout = CALLOUTS.get(n.attrs.get("class")) if n.tag == "blockquote" else None
            first = True
            for c in n.children:
                if isinstance(c, str) and not c.strip():
                    continue
                if first and callout and isinstance(c, Node) and c.tag == "p" and c.text() == callout[0]:
                    # Keep the generated label editable, with a native colour
                    # and paragraph indent. Body blocks retain normal styles.
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Mm(5 * (depth + 1))
                    p.paragraph_format.keep_with_next = True
                    inline(p, c, bold=True)
                    for run in p.runs:
                        run.font.color.rgb = RGBColor.from_string(callout[1])
                else:
                    block(c, depth + (n.tag == "blockquote"))
                first = False
        elif n.tag in {"dt", "dd"}:
            # Keep definitions as ordinary editable Word paragraphs. Preserve
            # loose definition paragraphs and nested block content in order.
            indent = depth + (n.tag == "dd")
            pending = []

            def flush():
                if any(isinstance(c, Node) or c.strip() for c in pending):
                    p = doc.add_paragraph()
                    p.paragraph_format.left_indent = Mm(5 * indent)
                    for c in pending:
                        inline(p, c, bold=n.tag == "dt")
                pending.clear()

            for c in n.children:
                if isinstance(c, Node) and c.tag in {"p", "div", "blockquote", "dl", "ul", "ol", "pre", "table", "hr", "h1", "h2", "h3", "h4", "h5", "h6", "details", "summary"}:
                    flush()
                    block(c, indent)
                else:
                    pending.append(c)
            flush()
        elif n.tag == "table":
            rows = rows_of(n)
            if not rows:
                return
            cols = max(map(len, rows))
            if not cols:
                return
            if cols > 20 or len(rows)*cols > 4000:
                raise ExportError("Table exceeds the 20-column or 4000-cell formatted export limit.")
            table = doc.add_table(rows=len(rows), cols=cols)
            table.style = "Table Grid"
            for i, row in enumerate(rows):
                if row and all(c.tag == "th" for c in row):
                    table.rows[i]._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
                for j, cell in enumerate(row):
                    p = table.cell(i, j).paragraphs[0]
                    align = {"left": WD_ALIGN_PARAGRAPH.LEFT, "center": WD_ALIGN_PARAGRAPH.CENTER, "right": WD_ALIGN_PARAGRAPH.RIGHT}
                    if cell.attrs.get("align") in align:
                        p.alignment = align[cell.attrs["align"]]
                    if cell.tag == "th" and (layout.profile != "standard" or layout.table_tint):
                        shade = OxmlElement("w:shd")
                        shade.set(qn("w:fill"), tint)
                        table.cell(i, j)._tc.get_or_add_tcPr().append(shade)
                    inline(p, cell, bold=cell.tag == "th")
        elif n.tag in {"ul", "ol"}:
            for number, li in enumerate((c for c in n.children if isinstance(c, Node) and c.tag == "li"), 1):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Mm(5*(depth+1))
                p.add_run(f"{number}. " if n.tag == "ol" else "• ")
                for index, c in enumerate(li.children):
                    # Markdown serializes loose lists (including footnotes)
                    # with indentation around block elements. Do not convert
                    # that formatting whitespace into Word line breaks.
                    if isinstance(c, str) and "\n" in c and not c.strip():
                        adjacent = li.children[max(0, index - 1):index] + li.children[index + 1:index + 2]
                        if any(isinstance(v, Node) and v.tag in {"p", "ol", "ul", "dl", "details", "summary"} for v in adjacent):
                            continue
                    if isinstance(c, Node) and c.tag in {"ol", "ul", "dl", "details", "summary"}:
                        block(c, depth+1)
                    else:
                        inline(p, c)
        elif n.tag == "pre":
            doc.add_paragraph(label(n), style="Caption")
            p = doc.add_paragraph()
            inline(p, n.text(), mono=True)
        elif n.tag == "hr":
            doc.add_paragraph("—")
        else:
            p = doc.add_heading("", int(n.tag[1])) if re.fullmatch(r"h[1-6]", n.tag) else doc.add_paragraph()
            if depth:
                p.paragraph_format.left_indent = Mm(5*depth)
            anchor = toc_links.get(id(n))
            if anchor and re.fullmatch(r"h[1-6]", n.tag):
                key = anchor.rsplit("-", 1)[1]
                start = OxmlElement("w:bookmarkStart")
                start.set(qn("w:id"), key)
                start.set(qn("w:name"), bookmark_name(anchor))
                p._p.append(start)
                inline(p, n)
                end = OxmlElement("w:bookmarkEnd")
                end.set(qn("w:id"), key)
                p._p.append(end)
            else:
                inline(p, n)
    block(root)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def pdf_document(title, root, layout=Layout(), enhanced=False, metadata=None, logo=None):
    import fitz
    # Only internally generated HTML and in-memory, normalized PNG assets.
    toc_links = html_toc_links(root)
    body = f"{export_heading(title, layout, metadata, logo, pdf=True)}<p class='notice'>{GRAPHIC_NOTICE if enhanced else NOTICE}</p>{html_node(root, True, layout, toc_links)}"
    headings = {toc_links[id(n)]: n for n in root.children if isinstance(n, Node)
                and re.fullmatch(r"h[1-6]", n.tag) and id(n) in toc_links}
    destinations = {}
    link_rects = []
    def position(pos, page_index):
        if pos.id in headings and pos.open_close & 1:
            destinations.setdefault(pos.id, (page_index, fitz.Point(pos.rect[0], pos.rect[1])))
        if pos.href and pos.href.startswith("#") and pos.href[1:] in headings:
            bounds = fitz.Rect(pos.rect)
            if not bounds.is_empty and rect.contains(bounds):
                link_rects.append((page_index, bounds, pos.href[1:]))

    archive = fitz.Archive()
    count = 0
    if logo:
        archive.add(logo.data, "corporate-logo.png")
        count = 1
    def add_assets(n):
        nonlocal count
        if not isinstance(n, Node):
            return
        if n.raster:
            archive.add(n.raster.data, n.raster_name)
            count += 1
        for c in n.children:
            add_assets(c)
    add_assets(root)
    story = fitz.Story(html=body, user_css=CSS + profile_css(layout), archive=archive)
    out = BytesIO()
    writer = fitz.DocumentWriter(out)
    page = fitz.Rect(0, 0, *(v*72/25.4 for v in layout.dimensions))
    margin = layout.margin_mm*72/25.4
    rect = page + (margin, margin, -margin, -margin)
    try:
        for page_index in range(MAX_PAGES):
            device = writer.begin_page(page)
            more, filled = story.place(rect)
            if headings:
                story.element_positions(lambda pos: position(pos, page_index))
            story.draw(device)
            writer.end_page()
            if not more:
                break
            if filled[3] <= filled[1]:
                raise ExportError("PDF content cannot fit on the page. Use HTML or Markdown export.")
        else:
            raise ExportError("PDF exceeds the 200-page limit. Split the document or use Markdown export.")
    finally:
        writer.close()
    data = out.getvalue()
    # MuPDF's layout may silently omit clipped tokens or table cells. Reject
    # suspect exports rather than delivering a file with missing source text.
    expected = Tree()
    expected.feed(body)
    def characters(value):
        return Counter(ch for ch in unicodedata.normalize("NFKC", value) if not ch.isspace())
    with fitz.open(stream=data, filetype="pdf") as result:
        actual = characters("".join(p.get_text() for p in result))
        if characters(expected.root.text()) - actual:
            raise ExportError("PDF layout could not retain all text. Use Word or HTML export, or simplify the document.")
        images = [info for p in result for info in p.get_image_info()]
        if len(images) < count or any(not (rect + (-1, -1, 1, 1)).contains(fitz.Rect(info["bbox"])) for info in images):
            raise ExportError("PDF layout could not retain all graphics within the page. Use Word or HTML export.")
        if destinations:
            # Match structural IDs, not extracted text (headings may repeat,
            # wrap, or contain inline formatting). Normalize skipped levels.
            outline = []
            levels = []
            for anchor, node in headings.items():
                if anchor not in destinations:
                    continue
                page_index, point = destinations[anchor]
                label = " ".join(node.text().split())[:160]
                if not label:
                    continue
                level = int(node.tag[1])
                while levels and level <= levels[-1]:
                    levels.pop()
                levels.append(level)
                outline.append([len(levels), label, page_index + 1, point.y])
            if outline:
                result.set_toc(outline)
            for page_index, bounds, anchor in link_rects:
                if anchor in destinations:
                    dest_page, point = destinations[anchor]
                    result[page_index].insert_link({"kind": fitz.LINK_GOTO, "from": bounds,
                                                    "page": dest_page, "to": point})
        if metadata:
            props = dict(result.metadata)
            props["title"] = metadata.get("title", title)
            for key in ("author", "subject", "keywords"):
                if key in metadata:
                    props[key] = metadata[key]
            result.set_metadata(props)
        header_logo = logo if layout.header_logo else None
        details = running_summary(metadata) if layout.header_details else ""
        advanced_header = layout.header_logo or layout.header_details or layout.header_alignment != "left"
        def width(text, size=8):
            return fitz.get_text_length(text, fontname="helv", fontsize=size)
        def aligned_x(total, alignment):
            return margin + (max(0, rect.width-total) if alignment == "right" else max(0, (rect.width-total)/2) if alignment == "center" else 0)
        def fit_line(text, available):
            # Built-in Latin font: use visible ASCII fallback for unsupported characters.
            # The original text is unchanged in the body/metadata.
            text = text.encode("cp1252", errors="replace").decode("cp1252")
            if width(text) <= available:
                return text
            while text and width(text + "...") > available:
                text = text[:-1]
            return text + "..."
        if metadata or destinations or layout.running_header or layout.page_numbers or layout.footer or header_logo or details:
            for idx, p in enumerate(result, 1):
                if idx == 1 and layout.cover and layout.hide_cover_chrome:
                    continue
                if advanced_header:
                    top = bool(layout.running_header or header_logo)
                    if top:
                        w, h = header_logo_size(header_logo) if header_logo else (0, 0)
                        gap = 6 if header_logo and layout.running_header else 0
                        line = fit_line(running_title(title, bool(header_logo)), rect.width-w-gap) if layout.running_header else ""
                        x = aligned_x(w + gap + width(line), layout.header_alignment)
                        baseline = margin-(21 if details else 10)
                        if header_logo:
                            bounds = fitz.Rect(x, baseline-h+2, x+w, baseline+2)
                            if not fitz.Rect(margin, 0, page.width-margin, margin).contains(bounds):
                                raise ExportError("Header logo cannot fit within page margins.")
                            p.insert_image(bounds, stream=header_logo.data)
                        if line:
                            p.insert_text((x+w+gap, baseline), line, fontsize=8)
                    if details:
                        line = fit_line(details, rect.width)
                        p.insert_text((aligned_x(width(line), layout.header_alignment), margin-7), line, fontsize=8)
                elif layout.running_header:
                    p.insert_text((margin, margin-12), title[:65], fontsize=8)
                page_label = f"Page {idx} of {len(result)}" if layout.page_numbers else ""
                if layout.footer_alignment != "split":
                    line = " | ".join(v for v in (layout.footer, page_label) if v)
                    if line:
                        size = min(8, 8*rect.width/max(width(line), 1))
                        if size < 6:
                            raise ExportError("Footer text cannot fit on this page. Use a shorter footer.")
                        p.insert_text((aligned_x(width(line, size), layout.footer_alignment), page.height-margin+16), line, fontsize=size)
                else:
                    if layout.footer:
                        available = rect.width - (100 if layout.page_numbers else 0)
                        size = min(8, 8 * available / max(width(layout.footer), 1))
                        if size < 6:
                            raise ExportError("Footer text cannot fit on this page. Use a shorter footer.")
                        p.insert_text((margin, page.height-margin+16), layout.footer, fontsize=size)
                    if page_label:
                        x = page.width-margin-width(page_label) if layout.footer else margin
                        p.insert_text((x, page.height-margin+16), page_label, fontsize=8)
            data = result.tobytes(garbage=3, deflate=True)
    return data


def export_document(title, content, fmt, *, layout=Layout(), assets=None, load_attachment=None, logo=None):
    # XML 1.0-incompatible control characters also cannot be emitted to Word.
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", title + content):
        raise ExportError("Document contains unsupported control characters. Use Markdown export.")
    root = model(content)
    metadata, _ = split_front_matter(content)
    raster_logo = None
    if logo is not None:
        from .export_graphics import normalize_logo
        raster_logo = normalize_logo(logo)
    if assets is not None:
        from .export_graphics import attach_graphics
        attach_graphics(root, assets, load_attachment or (lambda _: None), reserved_bytes=len(raster_logo.data) if raster_logo else 0)
    return {"html": html_document, "docx": word_document, "pdf": pdf_document}[fmt](title, root, layout, assets is not None, metadata, raster_logo)

