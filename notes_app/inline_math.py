"""Explicit inline equation delimiters for the existing Markdown renderer."""
import re

MAX_EQUATION = 10_000
# The two alternatives are disjoint. A paired backslash is TeX text, not a
# delimiter; reject nested delimiters and never consume a newline.
INLINE_PATTERN = r"(?<!\\)\\\((?P<tex>(?:[^\\\r\n]|\\[^()\r\n]){1,10000})\\\)"
INLINE_RE = re.compile(INLINE_PATTERN)


def inline_equation_extension():
    from xml.etree.ElementTree import Element

    from markdown.extensions import Extension
    from markdown.inlinepatterns import InlineProcessor
    from markdown.util import AtomicString

    class Equation(InlineProcessor):
        ANCESTOR_EXCLUDES = ("code", "pre")

        def handleMatch(self, match, data):
            tex = match.group("tex")
            if not tex.strip() or len(tex) > MAX_EQUATION:
                return None, None, None
            node = Element("span", {"class": "notes-inline-equation"})
            # Keep the complete literal source for non-JS clients and exports.
            # AtomicString prevents Markdown markup inside the TeX from being
            # interpreted as HTML/emphasis; the serializer escapes text.
            node.text = AtomicString(match.group(0))
            return node, match.start(0), match.end(0)

    class InlineEquationExtension(Extension):
        def extendMarkdown(self, md):
            # After inline code (190), before Markdown backslash escapes (180).
            md.inlinePatterns.register(Equation(INLINE_PATTERN, md), "notes-inline-equation", 185)

    return InlineEquationExtension()
