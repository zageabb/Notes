"""Render Markdown footnotes as static, numbered endnotes across preview panes."""
from xml.etree.ElementTree import Element


def static_endnotes(root, literal=str, backlink_space=None):
    """Remove generated fragment navigation while retaining the parser's numbering.

    IDs would be ambiguous in a split/comparison workspace. References therefore
    use visible bracketed numbers, and definitions remain in an ordered list.
    Work on the parsed tree, not the source or arbitrary raw HTML.
    """
    for sup in root.iter("sup"):
        if len(sup) != 1:
            continue
        link = sup[0]
        if (link.tag == "a" and link.get("class") == "footnote-ref"
                and link.get("href", "").startswith("#fn:")
                and (link.text or "").isascii() and (link.text or "").isdigit()):
            sup.text = literal("[" + link.text + "]")
            sup.remove(link)
            sup.attrib.pop("id", None)

    for section in root.iter("div"):
        if section.get("class") != "footnote" or section.find("ol") is None:
            continue
        for parent in section.iter():
            # The parser inserts a private placeholder for spacing before
            # generated backlinks. Remove it when the backlinks are removed.
            if backlink_space:
                if parent.text and backlink_space in parent.text:
                    parent.text = parent.text.replace(backlink_space, "")
                if parent.tail and backlink_space in parent.tail:
                    parent.tail = parent.tail.replace(backlink_space, "")
            for child in list(parent):
                if child.tag == "a" and child.get("class") == "footnote-backref":
                    index = list(parent).index(child)
                    if child.tail:
                        if index:
                            previous = parent[index - 1]
                            previous.tail = (previous.tail or "") + child.tail
                        else:
                            parent.text = (parent.text or "") + child.tail
                    parent.remove(child)
        # Preserve the ordered list and any formatting in the definitions.
        if not any(child.tag == "p" and child.get("class") == "notes-footnote-heading" for child in section):
            heading = Element("p", {"class": "notes-footnote-heading"})
            label = Element("strong")
            label.text = "Footnotes"
            heading.append(label)
            section.insert(1 if len(section) and section[0].tag == "hr" else 0, heading)
    return root


def static_footnote_extension():
    from markdown.extensions import Extension
    from markdown.extensions.footnotes import NBSP_PLACEHOLDER
    from markdown.treeprocessors import Treeprocessor
    from markdown.util import AtomicString

    class StaticEndnotes(Treeprocessor):
        def run(self, root):
            return static_endnotes(root, AtomicString, NBSP_PLACEHOLDER)

    class StaticFootnotes(Extension):
        def extendMarkdown(self, md):
            # Run after the built-in footnote numbering and duplicate-reference
            # processing, before the document is serialized and sanitized.
            md.treeprocessors.register(StaticEndnotes(md), "notes-static-footnotes", 1)

    return StaticFootnotes()
