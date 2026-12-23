"""Read-only task markers in parsed Markdown list items."""
import re
from xml.etree.ElementTree import Element

TASK_PATTERN = re.compile(r"^\[([ xX])\](?=[ \t]|$)")


def mark_task_items(root, literal=str):
    """Mark only leading task syntax in actual list items, before inline parsing."""
    for item in root.iter("li"):
        target = item
        # Loose Markdown lists wrap their first paragraph in a p node.
        if not (item.text or "").strip() and len(item) and item[0].tag == "p":
            target = item[0]
        text = target.text or ""
        match = TASK_PATTERN.match(text)
        if not match:
            continue
        marker = Element("span", {"class": "notes-task-marker"})
        marker.text = literal(match.group(0))
        marker.tail = text[match.end():]
        target.text = None
        target.insert(0, marker)
    return root


def task_list_extension():
    from markdown.extensions import Extension
    from markdown.treeprocessors import Treeprocessor
    from markdown.util import AtomicString

    class TaskMarkers(Treeprocessor):
        def run(self, root):
            return mark_task_items(root, AtomicString)

    class TaskExtension(Extension):
        def extendMarkdown(self, md):
            # The block parser has built lists; the inline processor (20)
            # has not yet resolved escaped brackets or reference links.
            md.treeprocessors.register(TaskMarkers(md), "notes-task-markers", 25)

    return TaskExtension()
