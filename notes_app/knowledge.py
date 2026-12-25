"""Packaged, read-only reference material shared by help and AI.

No database, arbitrary filenames, network calls or private article retrieval.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import hashlib
import re
from pathlib import Path

REGISTRY_VERSION = "1.29"
# Each row states the actual Notes v3 authoring and preview contract.
# Markdown export preserves source, not a guarantee of third-party rendering.
CAPABILITIES = (
    ("text-formatting", "Bold, italic, headings and inline code", "supported", "supported", "Standard source Markdown."),
    ("strikethrough", "Strikethrough and extended HTML formatting", "partial", "partial", "Use simple single-line ~~text~~ for strikethrough in preview and exports; Word uses native text formatting. Use ==text== or <mark>text</mark> for highlighting, <u>text</u> for underline, H<sub>2</sub>O for subscript and x<sup>2</sup> for superscript. These safe inline tags and simple highlight syntax are supported in the shared preview and formatted exports; Word uses editable text. PDF appearance depends on the rendering engine; attributes and arbitrary styling are not supported."),
    ("lists", "Ordered and unordered lists", "supported", "supported", "Nested lists depend on Markdown indentation."),
    ("tasks", "Task checkboxes", "partial", "supported", "Use - [ ] item or - [x] item (also [X]) at the start of a Markdown list item. Notes v3 previews show read-only disabled checkboxes; edit the source and save to change state. HTML, Word, PDF and Notes v2 retain visible text markers; no interactive export fields or task database."),
    ("tables", "Rectangular pipe tables and alignment", "supported", "supported", "Insert → Table; 1–50 data rows, 1–20 columns in structured editor; simple top-level tables."),
    ("rich-tables", "Merged cells and complex rich tables", "planned", "unsupported", "Use source for unsupported formats; rich merge/split deferred."),
    ("links-images", "Links and images", "partial", "partial", "Sanitized links/images; relative files are not automatically imported; linked PNG/JPEG attachments from the same document can be embedded in Formatted export. Custom heading anchors and sizing are not guaranteed."),
    ("code", "Fenced code and highlighting", "supported", "supported", "Insert → Code block; known languages highlighted locally, source is never executed."),
    ("quotes", "Block quotes and horizontal rules", "supported", "supported", "Standard Markdown."),
    ("callouts", "GFM-style callouts", "supported", "supported", "Start a blockquote with a standalone > [!NOTE], > [!TIP], > [!IMPORTANT], > [!WARNING] or > [!CAUTION] line, followed by quoted content. Preview and HTML/PDF use labelled static callouts; Word uses editable bold, coloured labels and indented body paragraphs for block-level callouts. Unknown markers remain ordinary quotes. No collapsible callouts, custom styles or guaranteed complex nesting fidelity."),
    ("mermaid", "Mermaid diagrams", "supported", "supported", "Insert → Mermaid; local strict renderer; Formatted export can embed raster diagrams; invalid or unsupported diagrams retain source."),
    ("graphviz", "Graphviz DOT", "supported", "unsupported", "Insert → Graphviz source; graphical renderer deferred."),
    ("math", "Fenced display equations", "supported", "supported", "Insert → Equation; use a fenced math block with KaTeX-compatible TeX, no dollar delimiters. Formatted export can rasterize native MathML."),
    ("inline-math", "Inline mathematics", "partial", "partial", r"Use \(P=VI\) in Markdown prose in Notes v3. Local KaTeX preview; up to 100 equations per pane. Dollar delimiters are not interpreted. Formatted export can embed inline equation PNGs within prose in Word, PDF and HTML; quick exports and Notes v2 retain literal TeX. Images are not native editable equations; block graphics and attachments take priority within the shared 16 slots."),
    ("footnotes", "Footnotes", "supported", "supported", "Use a reference such as [^source] and a definition [^source]: Note text. Preview and formatted exports show numbered references and a Footnotes list. Static endnotes, not clickable links or native Word/page-bottom footnotes; original Markdown remains editable."),
    ("abbreviations", "Abbreviations and custom dictionaries", "supported", "unsupported", "Review → Custom dictionary allows library/document terminology, abbreviations, POS, meanings, forms and explicit approval, JSON import/export and optional matching AI reference context. Markdown abbreviation markup is unsupported; custom approval is not STE approval. Review → STE vocabulary checks matches against an authorized, user-imported reference; no reference is shipped. Procedural/descriptive profiles add approximate sentence and paragraph lengths, possible passive voice, command/action and ambiguous sense review. An explicit AI rewrite proposal includes before/after findings and must be reviewed before applying. No compliance certification."),
    ("definitions", "Definition lists", "partial", "supported", "Write a term on one line followed by a colon and indentation on the next (e.g. :   Definition). Preview and HTML/PDF use definition lists; Word exports bold terms and indented editable definitions. Complex layout fidelity is not guaranteed."),
    ("collapsible", "Collapsible HTML sections", "partial", "supported", "Use <details markdown=\"1\">, <summary>Title</summary>, blank lines around Markdown body and </details>. Omit open to start collapsed; add open to start expanded. Native preview toggles are temporary, no document mutation. Formatted HTML/Word/PDF always expand all content, including nested sections. No arbitrary attributes, grouping, persistent toggle state or guaranteed complex layout fidelity."),
    ("metadata", "YAML front matter", "partial", "supported", "Use an initial --- line, flat lowercase title, author, subject, description, keywords, date (YYYY-MM-DD), version, status and reference key: value lines, then ---. Values are text, up to 255 characters; quote ambiguous values. Keywords are comma-separated text, not arrays. Preview and formatted files show a property table. The optional internal exportprofile scalar stores browser:Name or server:Name and is not printed in the property table. HTML includes metadata tags; Word includes native properties except date; PDF includes title, author, subject and keywords. Date is a declared document date, not a file creation timestamp. Library title/tags/identity and stored Markdown are unchanged. Unsupported, duplicate or malformed headers remain ordinary Markdown; full YAML, comments and nested structures are not supported."),
    ("comments-entities", "Comments and HTML entities", "partial", "partial", "Comments stripped from preview; entities generally decoded."),
    ("toc-page-breaks", "Automatic TOC and print page breaks", "partial", "supported", "Put [TOC] on its own top-level line with blank lines around it to generate a nested list of up to 200 top-level headings. Click an entry in Notes v3 preview/comparison to jump to that heading in its own pane; standalone HTML export uses local anchors. Word export contains an editable native contents field with a cached linked list: use Update Field in Word for current page numbers and headings. PDF has internal links and bookmarks with actual exported page destinations. Notes v2 retains a static list. Put [PAGEBREAK] on its own line between content blocks for a preview marker, Word page break, PDF page break and HTML print page break. Leading, trailing and consecutive breaks remain literal. Page numbers are not precomputed in the Word contents list; Word may include additional Heading 1–6 styles on update. PDF contents entries have no printed page numbers."),
    ("export", "Markdown, Word, PDF and HTML export", "partial", "partial", "Quick exports retain source; Formatted export embeds locally rendered Mermaid, display and inline equations, and linked PNG/JPEG attachments, with A4/Letter, orientation and margins. Choose Standard, Corporate or Technical report template; optionally add a separate cover, organisation branding and footer text (up to 60 printable ASCII characters each). Word/PDF support title headers, repeated footers and page numbers; HTML has a static footer and print cover break. Save up to 30 named export profiles in the browser-local library for the current Notes identity and app path; choose a default for Formatted export, or transfer settings using validated JSON (imports never overwrite names or activate an incoming default). Quick exports remain unchanged. Saved profile settings include branding/footer text, not documents, and are not server-synchronised or an access-control boundary. Custom styling and preview supports override heading and table header colours with readable contrast (4.5:1 against the intended background), generic sans/serif/monospace fonts, 9–14 pt body size, and left/centre cover alignment. Export dialog has a live style sample and Print layout opens a full-document PDF page preview using the actual renderer, cover, page layout, colours and graphics. Save first, choose settings, then Generate print preview; navigate pages and regenerate if settings change. Word/HTML may paginate differently. Preview images are read-only and temporary; the main Markdown preview is unchanged. Version-1 through version-4 profile files migrate to version 5 with applicable defaults. Select an optional PNG/JPEG corporate logo (1 MiB, 1200 px edge) for the cover or first page and print layout. Optional cover summary uses declared subject, author, date, version and status. The cover summary can be saved in a profile. Explicitly choose Include logo when saving profile and confirm to store a logo in the browser-local profile; reuse just the logo from a saved profile or apply all its settings. Version-5 profile JSON includes explicitly saved logos (2 MiB total library limit), with confirmation before import/export. Choose Classic, Compact or Report cover layout and optional printable ASCII cover subtitle (60 characters); the variants set cover-only spacing and title size, Report adds an accent rule. Save in named profiles and regenerate print preview after changing. Word/PDF running headers may repeat the selected logo and short reference, version and status from saved front matter. Set left/centre/right header alignment, standard/split, centred or right footer layout, and optionally hide running headers and footers on a separate cover. PDF print preview uses these settings; HTML retains static footer only. Server templates are a separate optional owner-only library for a verified provisioned private workspace. Explicitly load, select, save/update/delete, or copy between the server library and browser profiles without replacing existing names. Server writes require the current revision; reload after conflicts. The same 30-profile/2 MiB limits apply, including saved logos. Browser defaults remain local; no multiuser sharing or automatic synchronization. No imported Word templates. Home > New from template creates a separate new document from a built-in report, procedure, meeting minutes, project status or custom Markdown structure. Use required {{field_name}} placeholders and whole-value YAML placeholders; review generated Markdown and confirm creation in the selected destination. Custom content templates are separate from export-layout profiles. A verified owner with a provisioned private workspace can explicitly load and manage a separate server content library; copy a structure by selecting it and saving under an unused name in the other library. Reload after conflicts; no automatic synchronization, attachment reuse, sharing or AI mutations. In New from template choose Associated export profile to write a named browser/server reference to the source. Formatted export and Print layout offer Apply associated profile after resolving its exact name in that library; server profiles must be loaded explicitly. This uses the current saved settings, does not change defaults, and does not silently substitute a renamed or missing profile. Quick exports do not apply the association. Unsupported graphics retain source/descriptions."),
)
SECTION_CAPS = {
    1: ("text-formatting", "strikethrough"), 2: ("text-formatting",), 3: ("lists", "tasks"),
    4: ("tables", "rich-tables"), 5: ("links-images",), 6: ("code",), 7: ("quotes",),
    8: ("callouts",), 9: ("mermaid", "graphviz"), 10: ("math", "inline-math"),
    11: ("footnotes",), 12: ("abbreviations",), 13: ("definitions",), 14: ("collapsible",),
    15: ("metadata",), 16: ("comments-entities", "toc-page-breaks"), 17: ("export",),
}


# Status of formatted exports, not source retention or preview parity.
EXPORT_SUPPORT = {
    "text-formatting": ("supported", "supported", "supported"),
    "strikethrough": ("partial", "partial", "partial"),
    "definitions": ("partial", "partial", "supported"),
    "lists": ("partial", "supported", "supported"),
    "tables": ("supported", "partial", "supported"),
    "links-images": ("partial", "partial", "partial"),
    "code": ("partial", "partial", "partial"),
    "quotes": ("partial", "supported", "supported"),
    "callouts": ("partial", "partial", "supported"),
    "collapsible": ("partial", "partial", "supported"),
    "toc-page-breaks": ("partial", "partial", "partial"),
    "mermaid": ("partial", "partial", "partial"),
    "graphviz": ("partial", "partial", "partial"),
    "math": ("partial", "partial", "partial"),
    "inline-math": ("partial", "partial", "partial"),
    "tasks": ("partial", "partial", "partial"),
    "footnotes": ("partial", "partial", "supported"),
    "export": ("partial", "partial", "partial"),
    "comments-entities": ("partial", "partial", "partial"),
    "metadata": ("partial", "partial", "partial"),
}


def capability_registry():
    return {"version": REGISTRY_VERSION, "markdown_export_note": "Markdown export retains source and adds the document title after recognized front matter (otherwise at the start); rendering parity is not guaranteed.", "features": [
        {"id": key, "title": title, "editor": editor, "preview": preview, "markdown_export": "partial",
         "word_export": EXPORT_SUPPORT.get(key, ("unsupported",)*3)[0],
         "pdf_export": EXPORT_SUPPORT.get(key, ("unsupported",)*3)[1],
         "html_export": EXPORT_SUPPORT.get(key, ("unsupported",)*3)[2], "notes": detail}
        for key, title, editor, preview, detail in CAPABILITIES
    ]}


@dataclass(frozen=True)
class Passage:
    article_id: str
    section_id: str
    title: str
    heading: str
    version: str
    content: str
    capability_ids: tuple[str, ...]

    @property
    def citation(self):
        return f"{self.article_id}/{self.section_id}@{self.version}"

    def reference(self):
        return {"article_id": self.article_id, "section_id": self.section_id, "title": self.title,
                "heading": self.heading, "version": self.version, "citation": self.citation}

    def detail(self):
        return {**self.reference(), "content": self.content,
                "capabilities": [c for c in capability_registry()["features"] if c["id"] in self.capability_ids]}


@lru_cache(maxsize=1)
def passages():
    # The seed is a fixed, committed file, never a user-selected pathname.
    path = Path(__file__).resolve().parent.parent / "docs" / "knowledge" / "markdown-cheat-sheet.md"
    raw = path.read_text(encoding="utf-8")
    version = "1.0-" + hashlib.sha256(raw.encode()).hexdigest()[:12]
    starts = list(re.finditer(r"(?m)^## (\d+)\. ([^\n]+)$", raw))
    sections = []
    for index, match in enumerate(starts):
        number = int(match.group(1))
        end = starts[index+1].start() if index+1 < len(starts) else len(raw)
        sections.append(Passage("markdown-cheat-sheet", str(number), "Markdown cheat sheet", match.group(2),
                                version, raw[match.start():end].strip(), SECTION_CAPS.get(number, ())))
    if [p.section_id for p in sections] != [str(i) for i in range(1, 18)]:
        raise RuntimeError("Packaged Markdown cheat sheet sections are invalid.")
    # An additional generated article answers questions about actual support.
    capability_text = "## Current Notes capabilities\n\n" + "\n".join(
        f"- **{title}** — editor: {editor}; preview: {preview}. {detail}"
        for _, title, editor, preview, detail in CAPABILITIES)
    capability_text += (
        "\n\nMarkdown export preserves source; static HTML, Word and PDF are available in the Export ribbon. Quick exports retain source; Formatted export embeds local Mermaid, display/inline equations and linked PNG/JPEG attachments, with bounded raster rendering and source fallback. Page size, orientation and margins are configurable. Formatted export provides three reusable built-in templates with optional cover, branding and footer; Word/PDF can include title headers and page numbers."
        "\n\n### Current equation syntax\n\n"
        "````markdown\n```math\nP = V I\n```\n````"
        "\n\nUse Insert → Equation for this fenced display syntax. For inline mathematics in Notes v3, use the explicit delimiters \\( and \\), for example `\\(P=VI\\)`. Dollar delimiters are not interpreted; formatted exports can embed inline equation PNGs within prose, with source fallback. Quick exports retain literal TeX."
    )
    sections.append(Passage("notes-capabilities", "current", "Notes capability registry", "Current Notes capabilities",
                            REGISTRY_VERSION, capability_text, tuple(c[0] for c in CAPABILITIES)))
    return tuple(sections)


def passage_by_id(article_id, section_id):
    return next((p for p in passages() if p.article_id == article_id and p.section_id == section_id), None)


STOP = {"how", "can", "do", "i", "a", "an", "the", "to", "in", "is", "it", "of", "and", "or", "for", "my", "with", "please", "what", "does"}


def search_knowledge(query="", limit=50):
    tokens = set(re.findall(r"[\w-]+", query[:500].casefold())) - STOP
    if not query.strip():
        return list(passages())[:limit]
    if not tokens:
        return []
    ranked = []
    for p in passages():
        heading = p.heading.casefold()
        body = (p.content + " " + " ".join(c[1] + " " + c[4] for c in CAPABILITIES if c[0] in p.capability_ids)).casefold()
        # Exact word matches avoid substring hits (e.g. 'po' in 'supported').
        hwords = set(re.findall(r"[\w-]+", heading))
        twords = set(re.findall(r"[\w-]+", p.title.casefold()))
        bwords = set(re.findall(r"[\w-]+", body))
        def matched(word, words):
            return word in words or word + "s" in words or (word.endswith("s") and word[:-1] in words)
        score = sum(6 if matched(t, hwords) else 2 if matched(t, twords) else 1 if matched(t, bwords) else 0 for t in tokens)
        if score:
            ranked.append((score, p))
    return [p for _, p in sorted(ranked, key=lambda item: -item[0])[:limit]]


def knowledge_context(query):
    """Bound context and return only exact sources actually passed to the model."""
    selected = search_knowledge(query, limit=4)
    chunks, references, remaining = [], [], 10000
    for p in selected:
        # Specific capability notes override generic examples in the seed.
        details = "\n".join(f"{c['title']}: editor={c['editor']}; preview={c['preview']}. {c['notes']}" for c in p.detail()["capabilities"]) if p.article_id != "notes-capabilities" else "See generated registry below."
        text = f"[{p.citation}] {p.title} / {p.heading}\nRuntime capability registry {REGISTRY_VERSION}:\n{details}\nReference material:\n{p.content}"
        if len(text) > remaining:
            continue  # never claim a citation for an omitted source
        chunks.append(text)
        references.append(p.reference())
        remaining -= len(text) + 2
    return "\n\n".join(chunks), references

