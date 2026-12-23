"""Static, labelled Markdown callouts built from parsed blockquotes."""
import re
from xml.etree.ElementTree import Element, SubElement

# Class names and colours are fixed; user input cannot specify custom CSS.
CALLOUTS = {
    "notes-callout-note": ("Note", "245B92"),
    "notes-callout-tip": ("Tip", "237243"),
    "notes-callout-important": ("Important", "7149A0"),
    "notes-callout-warning": ("Warning", "965B09"),
    "notes-callout-caution": ("Caution", "A63232"),
}
MARKER = re.compile(r"^\[!(NOTE|TIP|IMPORTANT|WARNING|CAUTION)\][ \t]*(?:\n|$)", re.I | re.ASCII)


def callout_attribute(tag, name, value):
    return tag == "blockquote" and name == "class" and value in CALLOUTS


def mark_callouts(root):
    """Recognize a standalone marker on the first line of a quote.

    Run before inline parsing so escaped brackets and inline code remain
    literal. The remaining text and child blocks are parsed as usual.
    """
    for quote in root.iter("blockquote"):
        if not len(quote) or quote[0].tag != "p":
            continue
        paragraph = quote[0]
        match = MARKER.match(paragraph.text or "")
        if not match:
            continue
        css_class = "notes-callout-" + match.group(1).lower()
        quote.set("class", css_class)
        paragraph.text = paragraph.text[match.end():]
        if not paragraph.text and not len(paragraph):
            quote.remove(paragraph)
        heading = Element("p")
        SubElement(heading, "strong").text = CALLOUTS[css_class][0]
        quote.insert(0, heading)
    return root


def callout_extension():
    from markdown.extensions import Extension
    from markdown.blockprocessors import BlockQuoteProcessor
    from markdown.treeprocessors import Treeprocessor

    class CalloutBlockquotes(BlockQuoteProcessor):
        def run(self, parent, blocks):
            # Python-Markdown normally joins adjacent blockquotes even when
            # an unquoted blank line separates them. Keep such boundaries
            # when either side is a callout. Quoted blank lines remain inside
            # the original quote, preserving multi-paragraph bodies.
            match = self.RE.match(blocks[0])
            previous = self.lastChild(parent)
            if match and previous is not None and previous.tag == "blockquote":
                previous_callout = (len(previous) and previous[0].tag == "p"
                                    and MARKER.match(previous[0].text or ""))
                if MARKER.match(match.group(2)) or previous_callout:
                    # The stock processor reuses the last blockquote.
                    # Supply a fresh one without replacing its parsing logic.
                    SubElement(parent, "blockquote")
            return super().run(parent, blocks)

    class Callouts(Treeprocessor):
        def run(self, root):
            return mark_callouts(root)

    class CalloutExtension(Extension):
        def extendMarkdown(self, md):
            # Parsed blockquote structure is available; inline parser (20)
            # has not yet resolved escapes, code or reference links.
            md.parser.blockprocessors.register(CalloutBlockquotes(md.parser), "quote", 20)
            md.treeprocessors.register(Callouts(md), "notes-callouts", 27)

    return CalloutExtension()
