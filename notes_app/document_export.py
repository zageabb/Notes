"""Offline, read-only exports using the existing Markdown/Office/PDF dependencies.

No external resources or executable markup are passed to the PDF or Word engines.
The saved Markdown remains authoritative; unsupported diagrams retain labelled source.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
from io import BytesIO
import re
import textwrap
import unicodedata

import bleach

from .services import render_markdown

MAX_SOURCE = 512 * 1024
MAX_NODES = 20000
MAX_PAGES = 200
FORMATS = {
    "html": "text/html",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "pdf": "application/pdf",
}
NOTICE = "Export: diagrams and equations are retained as source; images are represented by text. The original Markdown is available separately."
TAGS = set("p pre code h1 h2 h3 h4 h5 h6 table thead tbody tr th td hr br blockquote ul ol li img a strong b em i div span".split())
VOID = {"br", "hr", "img"}


class ExportError(ValueError):
    pass


@dataclass
class Node:
    tag: str
    attrs: dict = field(default_factory=dict)
    children: list = field(default_factory=list)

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
    # The second sanitizer deliberately excludes class/style, data URLs and
    # arbitrary attributes. No image source survives to the rendering engines.
    text = bleach.clean(render_markdown(content), tags=TAGS,
                        attributes={"a": ["href"], "img": ["alt"], "code": ["class"],
                                    "td": ["align"], "th": ["align"]},
                        protocols={"http", "https", "mailto"}, strip=True)
    parser = Tree()
    parser.feed(text)
    parser.close()
    return parser.root


def label(n):
    code = next((c for c in n.children if isinstance(c, Node) and c.tag == "code"), None)
    language = code.attrs.get("class", "").removeprefix("language-") if code else ""
    language = language if re.fullmatch(r"[\w+.-]{1,40}", language) else "text"
    return f"{language} source" if language in {"mermaid", "math", "dot", "graphviz", "latex", "tex"} else f"Code ({language})"


def target(n):
    href = n.attrs.get("href", "")
    return href if re.match(r"^(https?://|mailto:)", href, re.I) else ""


def html_node(n, pdf=False):
    if isinstance(n, str):
        # MuPDF can clip otherwise unbreakable tokens. Insert visible line-break
        # opportunities for long tokens in PDF only; HTML/Word retain the source.
        if pdf:
            n = re.sub(r"\S{61,}", lambda m: " ".join(textwrap.wrap(m.group(), 60, break_on_hyphens=False)), n)
        return escape(n)
    if n.tag == "img":
        return escape("[Image: " + (n.attrs.get("alt") or "no description") + "]")
    if n.tag == "pre":
        raw = n.text()
        if pdf:
            raw = "\n".join("\n".join(textwrap.wrap(line, 76, expand_tabs=True,
                replace_whitespace=False, drop_whitespace=False, break_on_hyphens=False)) or ""
                for line in raw.split("\n"))
        return f'<p class="source-label">{escape(label(n))}</p><pre>{escape(raw)}</pre>'
    body = "".join(html_node(c, pdf) for c in n.children)
    if n.tag == "a":
        href = target(n)
        if href:
            return body + " (" + escape(href) + ")" if pdf else f'<a href="{escape(href, quote=True)}">{body}</a>'
        return body
    align = n.attrs.get("align")
    attr = f' align="{align}"' if n.tag in {"th", "td"} and align in {"left", "center", "right"} else ""
    if n.tag in VOID:
        return f"<{n.tag}>"
    return f"<{n.tag}{attr}>{body}</{n.tag}>"


CSS = """
body {font-family:sans-serif;color:#182536;font-size:11pt;line-height:1.45}
h1,h2,h3,h4,h5,h6 {color:#183c5a; page-break-after:avoid}
table {border-collapse:collapse;width:100%;margin:0.8em 0}
th,td {border:1px solid #aebdca;padding:5px;vertical-align:top;overflow-wrap:anywhere}
th {background:#e4edf4;text-align:left}
pre {font-family:monospace;font-size:9pt;background:#eff3f7;padding:8px;white-space:pre-wrap;overflow-wrap:anywhere}
code {font-family:monospace}
blockquote {border-left:3px solid #9ab0c1;margin-left:0;padding-left:12px}
.notice,.source-label {font-size:9pt;color:#425569}
a {color:#235e89}
"""


def html_document(title, root):
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'
            f'<title>{escape(title)}</title><style>{CSS}body{{max-width:900px;margin:32px auto;padding:0 24px}}'
            '@media print{body{margin:0;padding:0}}</style></head><body>'
            f'<h1>{escape(title)}</h1><p class="notice">{NOTICE}</p>{html_node(root)}</body></html>').encode()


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


def word_document(title, root):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Mm, Pt
    from docx.oxml import OxmlElement

    doc = Document()
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(20)
    section.top_margin = section.bottom_margin = Mm(20)
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].font.size = Pt(11)
    doc.add_heading(title, 0)
    doc.add_paragraph(NOTICE, style="Caption")

    def inline(p, item, bold=False, italic=False, mono=False):
        if isinstance(item, str):
            r = p.add_run(item)
            r.bold, r.italic = bold or None, italic or None
            if mono:
                r.font.name = "Courier New"
                r.font.size = Pt(9)
            return
        if item.tag == "br":
            p.add_run().add_break()
        elif item.tag == "img":
            inline(p, "[Image: " + (item.attrs.get("alt") or "no description") + "]", bold, italic)
        else:
            for c in item.children:
                inline(p, c, bold or item.tag in {"strong", "b"}, italic or item.tag in {"em", "i"}, mono or item.tag == "code")
            if item.tag == "a" and target(item):
                inline(p, " (" + target(item) + ")", bold, italic)

    def block(n, depth=0):
        if isinstance(n, str):
            if n.strip():
                doc.add_paragraph(n.strip())
            return
        if n.tag in {"div", "blockquote"}:
            for c in n.children:
                block(c, depth + (n.tag == "blockquote"))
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
                    inline(p, cell, bold=cell.tag == "th")
        elif n.tag in {"ul", "ol"}:
            for number, li in enumerate((c for c in n.children if isinstance(c, Node) and c.tag == "li"), 1):
                p = doc.add_paragraph()
                p.paragraph_format.left_indent = Mm(5*(depth+1))
                p.add_run(f"{number}. " if n.tag == "ol" else "• ")
                for c in li.children:
                    if isinstance(c, Node) and c.tag in {"ol", "ul"}:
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
            inline(p, n)
    block(root)
    out = BytesIO()
    doc.save(out)
    return out.getvalue()


def pdf_document(title, root):
    import fitz
    # Only internally generated HTML, no resource archive, images or raw hrefs.
    body = f"<h1>{escape(title)}</h1><p class='notice'>{NOTICE}</p>{html_node(root, True)}"
    story = fitz.Story(html=body, user_css=CSS)
    out = BytesIO()
    writer = fitz.DocumentWriter(out)
    page = fitz.paper_rect("a4")
    rect = page + (48, 48, -48, -48)
    try:
        for _ in range(MAX_PAGES):
            device = writer.begin_page(page)
            more, filled = story.place(rect)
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
    return data


def export_document(title, content, fmt):
    # XML 1.0-incompatible control characters also cannot be emitted to Word.
    if re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", title + content):
        raise ExportError("Document contains unsupported control characters. Use Markdown export.")
    root = model(content)
    return {"html": html_document, "docx": word_document, "pdf": pdf_document}[fmt](title, root)
