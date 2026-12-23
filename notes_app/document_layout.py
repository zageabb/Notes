"""Explicit Markdown layout markers; never modify stored source."""
import re
from xml.etree.ElementTree import Element, SubElement

TOC_CLASS = "notes-generated-toc"
BREAK_CLASS = "notes-page-break"
LAYOUT_CLASSES = {TOC_CLASS, BREAK_CLASS}
MAX_HEADINGS = 200
HEADING_ATTR = "data-notes-heading"
ENTRY_CLASS = "notes-toc-entry"
# Python-Markdown private inline placeholders cannot be copied into new text.
PLACEHOLDER = re.compile(r"\x02[^\x03]*\x03")


def layout_attribute(tag, name, value):
    return tag == "div" and name == "class" and value in LAYOUT_CLASSES


def heading_key(value):
    """Accept only bounded canonical numeric identifiers, not selectors/URLs."""
    return value if isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,2}", value) and int(value) <= MAX_HEADINGS else None


def heading_attribute(tag, name, value):
    return bool(re.fullmatch(r"h[1-6]", tag) and name == HEADING_ATTR and heading_key(value))


def toc_span_attribute(tag, name, value):
    return tag == "span" and ((name == "class" and value == ENTRY_CLASS) or (name == HEADING_ATTR and heading_key(value) is not None))


def mark_layout(root):
    """Recognize exact standalone root paragraphs before inline resolution."""
    children = list(root)
    break_indexes = {i for i, n in enumerate(children) if n.tag == "p" and not len(n) and (n.text or "").strip() == "[PAGEBREAK]"}
    toc_seen = False
    for i, node in enumerate(children):
        if node.tag != "p" or len(node):
            continue
        marker = (node.text or "").strip()
        if marker == "[TOC]" and not toc_seen:
            node.tag = "div"
            node.set("class", TOC_CLASS)
            node.text = None
            toc_seen = True
        elif marker == "[PAGEBREAK]" and i > 0 and i < len(children) - 1:
            # Leading/trailing/adjacent breaks remain literal to avoid
            # surprising blank pages or a PDF renderer with no progress.
            if i - 1 in break_indexes or i + 1 in break_indexes:
                continue
            node.tag = "div"
            node.set("class", BREAK_CLASS)
            node.text = "Page break"
    return root


def populate_toc(root, literal=str):
    """Generate a static hierarchy from top-level parsed Markdown headings."""
    toc = next((n for n in root if n.tag == "div" and n.get("class") == TOC_CLASS), None)
    if toc is None or len(toc):
        return root
    SubElement(SubElement(toc, "p"), "strong").text = "Contents"
    headings = []
    for n in root:
        if re.fullmatch(r"h[1-6]", n.tag):
            label = " ".join(PLACEHOLDER.sub("", "".join(n.itertext())).split())
            if label:
                headings.append((int(n.tag[1]), label[:160] + ("…" if len(label) > 160 else ""), n))
    if not headings:
        SubElement(toc, "p").text = "No headings."
        return root
    # One list depth per increasing heading level, regardless of skipped
    # levels. Every entry appears once, in actual document order.
    base = SubElement(toc, "ul")
    stack = []
    for index, (level, label, heading) in enumerate(headings[:MAX_HEADINGS], 1):
        key = str(index)
        heading.set(HEADING_ATTR, key)
        while stack and level <= stack[-1][0]:
            stack.pop()
        target = base if not stack else stack[-1][2]
        if target is None:
            parent = stack[-1][1]
            target = SubElement(parent, "ul")
            old_level, old_item, _ = stack[-1]
            stack[-1] = (old_level, old_item, target)
        item = SubElement(target, "li")
        SubElement(item, "span", {"class": ENTRY_CLASS, HEADING_ATTR: key}).text = literal(label)
        stack.append((level, item, None))
    if len(headings) > MAX_HEADINGS:
        SubElement(toc, "p").text = f"Contents limited to the first {MAX_HEADINGS} headings."
    return root


def document_layout_extension():
    from markdown.extensions import Extension
    from markdown.treeprocessors import Treeprocessor
    from markdown.util import AtomicString

    class Mark(Treeprocessor):
        def run(self, root):
            return mark_layout(root)

    class Populate(Treeprocessor):
        def run(self, root):
            return populate_toc(root, AtomicString)

    class LayoutExtension(Extension):
        def extendMarkdown(self, md):
            md.treeprocessors.register(Mark(md), "notes-layout-markers", 28)
            md.treeprocessors.register(Populate(md), "notes-layout-toc", 0)

    return LayoutExtension()
