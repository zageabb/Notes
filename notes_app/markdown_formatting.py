"""Conservative additional Markdown text formatting."""
import re

# Match a single-line, explicit double-tilde pair without consuming a
# longer fence or a neighbouring tilde. Keep non-matching text literal.
STRIKE_PATTERN = r"(?<!~)~~(?!~|\s)(?P<body>[^~\r\n]{1,10000}?)(?<!\s)~~(?!~)"
STRIKE_RE = re.compile(STRIKE_PATTERN)


def strikethrough_extension():
    from xml.etree.ElementTree import Element

    from markdown.extensions import Extension
    from markdown.inlinepatterns import InlineProcessor

    class Strike(InlineProcessor):
        ANCESTOR_EXCLUDES = ("code", "pre", "del")

        def handleMatch(self, match, data):
            node = Element("del")
            # Nested ordinary emphasis and code placeholders are resolved by
            # Markdown's inline tree processor, unlike a raw HTML injection.
            node.text = match.group("body")
            return node, match.start(0), match.end(0)

    class StrikeExtension(Extension):
        def extendMarkdown(self, md):
            # Enable the conventional escaped tilde without mutating a shared
            # class-level list. The escape processor runs before this pattern.
            if "~" not in md.ESCAPED_CHARS:
                md.ESCAPED_CHARS = [*md.ESCAPED_CHARS, "~"]
            # After links, inline code, backslash escapes and raw HTML; before
            # the ordinary emphasis processors.
            md.inlinePatterns.register(Strike(STRIKE_PATTERN, md), "notes-strike", 75)

    return StrikeExtension()
