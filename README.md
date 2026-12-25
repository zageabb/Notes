# Notes v2.0.0

Notes is a lightweight local-first personal knowledge workspace. v2 replaces the original single-table Flask notes screen with a three-pane notebook, Markdown editor and local Ollama assistant while preserving the existing SQLite note data.

## Ubuntu server deployment

Verified deployment target:

| Endpoint | Host TCP port | LAN URL |
|---|---:|---|
| Application | 5063 | `http://192.168.1.249:5063/` |

Checkout: `/home/zageabb/flask/Notes`.

Existing user-systemd deployment:

```bash
systemctl --user status migrated-flask@Notes.service
systemctl --user cat migrated-flask@Notes.service
```

The application entry point remains `app.py`. The default runtime port is now 5063 so a direct launch matches the registered server port unless `PORT` or `NOTES_PORT` overrides it.

UDA auto-updates the registered `main` checkout. Its update hook builds the locked frontend in an isolated checkout with Node.js 22 or later and validates the Vite manifest. Its restart hook selects the assets built for the current Git revision, restarts the existing service, and checks the API, both UI routes, and the served assets. UDA's rollback calls the same restart hook after restoring the prior revision, so it selects that revision's cached assets. Keep the current and previous asset directories in the deployment agent's `notes-frontend` state directory. The hooks leave the live `instance/` directory in place.

`uda.v2.yaml` declares the build and runtime for UDA onboarding. For the existing registry entry, install `scripts/uda-frontend.py` outside the checkout (including for rollback), append its `build --node-bin <node-bin-directory>` invocation to `update_commands`, and use its `restart` invocation as `restart_command`. Set `health_url` to `http://127.0.0.1:5063/v3`. Before switching the registry, build the running revision and move any manually installed `static/v3` directory into the deployment backup. Initialize the managed symlink with the restart hook. ForgeBridge continues to run regression tests.

## v2 features

- responsive three-pane workspace with resizable Notes and AI panes
- notebooks, tags, pinned notes, favourites, archive and Trash
- fast SQLite FTS5 search with a safe LIKE fallback
- Markdown editing and sanitised preview
- Mermaid fenced-block rendering in preview when the browser Mermaid library is available
- autosave with explicit save status and `Cmd/Ctrl+S`
- non-destructive note revision history and restore
- attachments for images, PDF, DOCX, XLSX/XLSM, PPTX, TXT, Markdown, CSV, JSON, XML and LOG
- searchable text extraction from supported document attachments
- local Ollama settings, model discovery and live generation test
- current-note or all-notes AI chat
- review-first AI skills: summarise, improve wording, extract actions, suggest tags/title, create diagrams and find related notes
- reviewable AI title/content/tag proposals before they are written into the editor
- individual Markdown export and complete ZIP backup
- dark/light theme and keyboard search (`Cmd/Ctrl+K`)
- health endpoint at `/api/health`

## Existing database migration

v2 is deliberately additive. At startup it:

1. keeps the existing `note` table and its `id`, `title`, `content` and legacy `image` values;
2. adds the v2 note fields when they are missing;
3. creates Notebook, Tag, Attachment and NoteRevision tables;
4. creates an `Inbox` notebook and assigns existing notes to it;
5. builds the FTS5 index when the local SQLite build supports FTS5.

Back up the `instance/` directory before the first production upgrade even though the migration is non-destructive.

## Local run

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python app.py
```

Open `http://127.0.0.1:5063/`.

## Ollama

Defaults:

```text
http://192.168.1.249:11434
qwen3:14b
```

Use **Settings** inside Notes to change the Ollama server or model and run a real generation test. Settings are stored under the ignored Flask `instance/` directory.

AI is optional: note capture, Markdown, search, attachments, history and export work without Ollama.

## Configuration

| Variable | Default |
|---|---|
| `NOTES_HOST` | `0.0.0.0` |
| `NOTES_PORT` | `5063` |
| `NOTES_SECRET_KEY` | ephemeral process secret |
| `NOTES_MAX_UPLOAD_MB` | `64` |
| `NOTES_OLLAMA_URL` | `http://192.168.1.249:11434` |
| `NOTES_OLLAMA_MODEL` | `qwen3:14b` |
| `NOTES_OLLAMA_EMBEDDING_MODEL` | `nomic-embed-text` |
| `NOTES_DATABASE_URI` | `sqlite:///instance/notes.db` |
| `NOTES_UPLOAD_FOLDER` | `instance/uploads` |

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Documentation

- `DID.md` — architecture and design decisions
- `TODO.md` — v2.1/v2.2 follow-on work
- `RELEASE_NOTES.md` — release changes
- `AGENTS.md` — development guidance for coding agents

## Security boundary

v2 removes the hard-coded Flask secret, validates attachment extensions, bounds uploads, sanitises rendered Markdown and keeps all AI changes review-first. The current deployment remains designed for a trusted LAN. Authentication/roles and stronger CSRF controls are planned before any Internet exposure.

## Experimental Notes 3 workspace

The existing v2 interface remains the default. To build the React frontend using Node 22+:
```sh
cd frontend
npm ci --no-audit --no-fund
npm test
npm run build
cd ..
```
Open `/v3` (or `/apps/notes/v3` via UDA). Return to the existing root using **Notes v2**. No database schema migration is introduced in this phase. This is a single-user Markdown preview, not a production multiuser or STE release. For isolated installation and rollback see [docs/V2_ROLLBACK.md](docs/V2_ROLLBACK.md). The v3 roadmap is [docs/NOTES_V3_DESIGN.md](docs/NOTES_V3_DESIGN.md).

Phase 1.1 adds a paginated notebook document explorer, recent/filtered views, independently scrolling workspace panels, resizable keyboard-accessible dividers, optional proportional split scrolling and browser-local layout preferences. No schema changes; the v2 root remains available.

Phase 1.2: choose **Home → Import Markdown**, select one or more UTF-8 `.md` or `.markdown` files and a destination notebook, then confirm. The filename becomes the title; Markdown source (including front matter and line endings, except a UTF-8 BOM) is retained as an editable note. Existing documents are never overwritten. Limits: 25 files, 2 MiB per file, 10 MiB total. Referenced assets remain links; folder/ZIP import and curated Knowledge Library management are later phases.

## Phase 2A: optional UDA owner access

The opt-in `NOTES_AUTH_MODE=uda-owner` reuses UDA identity and its proxy assertion, restricting all private routes to one configured account. The default legacy mode and data are unchanged. **Do not enable on production until the UDA health/restart integration and proxy/browser tests are complete.** See [identity and workspace access](docs/NOTES_V3_IDENTITY.md) for prerequisites and later multiuser ACL scope.

## Phase 1.3: recursive notebook sections

Create sections beneath notebooks or other sections in Notes v3. Use ellipsis/right-click actions for renaming, moving and reordering, or drag items into a destination and confirm. Import Markdown into a section; select scoped search/AI context. Inbox is protected and nonempty section deletion is blocked. Additive database migration requires a verified backup before deployment. Read [section operation and rollback guidance](docs/NOTES_V3_SECTIONS.md).

## Phase 2B.1: private owner workspace

When UDA owner mode has been activated and independently verified, Notes v3 exposes **Set up workspace** for the configured owner only. Confirm a verified current backup to adopt the library into one private workspace; ownership survives restart and prevents legacy unauthenticated fallback. No additional accounts or sharing are enabled. Default legacy installations only receive additive empty ownership tables. Follow [identity prerequisites and recovery](docs/NOTES_V3_IDENTITY.md) before provisioning or deployment.

## Phase 2B.2: PostgreSQL compatibility

SQLite remains the default. Install the separate optional driver profile and follow [PostgreSQL migration and rehearsal](docs/NOTES_POSTGRESQL.md) to validate a backup and explicitly copy into an empty test database. Do not change the production database URI until real PostgreSQL validation, backup and cutover approval are complete.

### Phase 2B.3B.1: prepare future workspace members

After explicit private workspace adoption, the owner can plan, amend or withdraw
future member roles in the Private workspace dialog. Changes are audited and
included in workspace backup. This does not invite or authenticate other users;
the owner gate remains in force. See the [identity design](docs/NOTES_V3_IDENTITY.md).

### Phase 3A: structured Markdown tables

Choose **Insert → Table**. The table editor allows you to insert a new simple
pipe table or select an existing one by its source line; edit headers and cells,
add/remove rows and columns, and set column alignment. Apply changes to the
draft, then save the document normally. No change to stored document format.
The editor supports explicit rectangular top-level pipe tables with 1–50 data
rows and 1–20 columns, including escaped pipes and matched inline code spans.
Unsupported or ambiguous structures remain in source mode. Merged cells,
rich tables and Word/PDF export are later work.

### Phase 3B: technical blocks and equations

In **Insert**, choose Code block, Mermaid, Equation or Graphviz source.
The technical block editor lets you select an existing simple top-level
fenced block, change its language and source, or create a new block. Apply
changes to the draft and save normally. Code is never executed. The preview
includes source copy controls, existing local code highlighting and Mermaid
rendering, and locally bundled KaTeX display math for fenced math blocks
(e.g. TeX source `P=VI`). Invalid diagrams/equations retain their source.
Graphviz DOT is editable source only; graphical Graphviz rendering is not implemented yet. Unsupported or ambiguous blocks remain
editable in Markdown source. No new dependency installation or schema change
is required: KaTeX is already in the pinned Mermaid dependency tree.

### Phase 3C.1: built-in Knowledge Library

Choose **Knowledge** in Notes v3 to browse and search the built-in Markdown
cheat sheet and current capability registry without starting an AI model.
Each section has an exact version, source/preview and copy controls. Append
reference source to the current document draft only by explicit selection.
The AI panel offers **Built-in knowledge only** (no personal notes or
attachments are sent) and an optional built-in reference checkbox for normal
chat and skills. Links labelled References supplied identify the actual
reference material included in the model prompt; they do not certify its
answer. Existing proposals still require approval. Custom articles,
dictionary management and full export parity remain future phases.

### Phase 4A.1: formatted document exports

Save your document, open **Export**, then choose Markdown, HTML, Word or PDF.
HTML is standalone static content, Word has editable simple tables, and PDF uses
A4 pagination. The existing Markdown endpoint and ZIP backup remain unchanged.
No AI or network rendering is used. Code, diagrams and equations remain
labelled source in formatted exports; image alt-text placeholders are emitted
instead of embedding or downloading images. HTML links are clickable; Word/PDF
include absolute link addresses as text. Formatted export is limited to 512 KiB
source; extremely complex content or PDF layout loss returns an explicit error.
Use Markdown for exact source. Templates and graphical export parity follow in
a later phase. No new dependencies or database migrations are required.

### Phase 4A.2: graphics and page profiles

Save the document and choose **Export → Formatted export…**. Select HTML,
Word or PDF, paper A4/Letter, portrait/landscape and 15/20/25 mm margins.
Word/PDF also offer a title header and page numbers. HTML supplies print-page
CSS, not running headers or page numbers. Existing quick exports retain source.

The browser uses local Mermaid and KaTeX/native MathML to produce PNG graphics;
if rendering fails, confirm the labelled source fallback. PNG/JPEG images
linked to the same document's attachments (e.g. `![Panel](attachments/42)`)
are embedded by the server; use **Insert image** beside an uploaded image to
create that link in the draft, then save. No remote URL is fetched. Only 16 eligible graphics are considered (display blocks and linked attachments
first, inline equations second); each bounded to 4 MiB, 2400 px,
4 megapixels, with a 12 MiB aggregate normalized graphic limit. Unsupported,
oversized or missing images retain descriptions. Large requests are rejected.
Word tables remain editable; diagrams and equations are raster pictures, not
native editable shapes/equations. Graphviz source and the exact Markdown remain
available. Custom template files, native graphics and full parity are later
work. No new CI container or dependency changes.

### Phase 5A: custom dictionary

Open **Review → Custom dictionary**. Choose **Library / workspace** or
**Current document**, enter a technical term or abbreviation, part of speech,
meaning/expansion, optional alternative forms and source, then explicitly
approve it when reviewed. Draft entries are not used by the AI. Edits require
re-approval in the UI. JSON exports are portable; imports are atomic, never
overwrite duplicates and always start as drafts (up to 250 entries, 2 MiB per
batch). Dictionary data is included in the Notes ZIP metadata and database.
Existing databases receive an additive table; keep the verified backup before
deployment. Explicit owner workspace adoption moves legacy dictionary entries
into the private workspace. Permanently deleting a document removes its
document dictionary.

In the AI panel, optionally check **Include matching approved custom
terminology**. The assistant receives only matching reviewed entries from
the workspace and the relevant current document; supplied term versions
are displayed. Built-in knowledge-only mode excludes custom terminology.
The model cannot change the dictionary or documents directly. Custom
approval is not ASD-STE100 approval. The official standard is not bundled; the
Phase 6A checker uses a separately imported reference.

### Phase 6A: STE vocabulary review

Open **Review → STE vocabulary check** to check the current Markdown body against a locally imported, user-authorized reference and the scoped custom dictionary. No normative vocabulary is shipped. Findings are lexical, not certification; optional AI context remains opt-in and changes require approval. See [reference format and limits](docs/ste-reference.md).

### Phase 6B: writing review and approval-bound STE rewrite

Select a procedural or descriptive profile to inspect approximate length and contextual review findings alongside vocabulary. Explicitly request an AI rewrite of the saved body; compare original and proposed Markdown and before/after findings, acknowledge review, apply to draft and save separately. The checker is not a complete implementation of ASD-STE100 and cannot certify compliance. See [writing review limits](docs/ste-reference.md#phase-6b-writing-profiles-and-ai-rewrite).

### Phase 7A: AI document operations

Open **Review → AI document operations**, select saved sources and an optional destination, confirm sending the selected context, and generate a proposal. Review exact before/after Markdown and move destinations, then explicitly approve the atomic batch. Existing documents get recovery revisions and receipts are available in recent plans. No direct model writes, deletion or multiuser activation. See [operation plan design and limits](docs/ai-document-operations.md).

### Phase 7B: library restructuring and recovery

In the same Review dialog, select saved sources or whole recursive section trees, and an existing destination. Propose section creation, renaming or moving, and non-destructive document merges and splits. Inspect every affected descendant before approval. Document-only batches can be undone atomically when none of the affected documents or locations have changed; section batches have manual recovery receipts. See [operation plan design and limits](docs/ai-document-operations.md).

### Phase 8A: Python Script Studio

Open **Review → Python Script Studio**. Select saved documents, open or write a local .py script using the bounded Python-syntax document SDK, then generate a preview. Approve the exact document plan separately to apply it. Optional AI drafting sends instructions only, never document contents. Arbitrary Python, imports, external packages, filesystem access and network access are not available in this first increment. See [Script Studio](docs/script-studio.md).

### Phase 8B: optional isolated Python runner

Script Studio also supports opt-in general-purpose Python against selected document copies inside a local approved rootless Podman image. It remains disabled by default; no live container or deployment change. See [isolated Python runner and independent acceptance](docs/isolated-python.md) before enabling. The bounded mode remains available.

### Phase 8C: reusable script library

Open **Review → Python Script Studio → Saved script library**. Save the editor source with a name, category, description and runtime, load historical versions, or archive scripts without deleting their history. Optionally allow AI to recommend a script using only its current metadata; loading is not execution. Preview and apply require separate approvals. See [script library](docs/script-library.md).

### Phase 8D: generated file attachments

In the isolated Python runtime, use `attach(note_id, filename, data)` to
generate a file for an existing selected document. Review the exact file
and explicitly approve the file-only plan. See [generated file limits and
recovery](docs/generated-files.md). Real runner acceptance is still required.

### Phase 8E: generated file recovery

Open an applied file plan in Script Studio. Approve undo to remove only its
generated attachments. Existing attachments and later document edits remain
unchanged. A receipt download checks the original file identity and hash.
Retry incomplete storage cleanup from the receipt. See [file recovery](docs/generated-files.md#undo-a-file-plan-phase-8e).

### Phase 8F — combined document and generated-file plans

In the optional isolated runtime, use `output = create(title, content)` and
`attach(output, filename, data)` to generate a document and attachment in
one approval. Merge and split return the same type of output reference;
selected existing documents can also be updated and receive files. Review
and approve all operations together. Undo is conditional on unchanged
affected documents and exact generated files. See [generated files](docs/generated-files.md).

### AI document comparison (DEV-029A)

Select a saved document and choose **Compare**, or use **Improve wording**, an
explicit **Rewrite in Compare** instruction, or a chat request that starts
with "rewrite". The original and the proposed document use separate source
and rendered Markdown panes, with Mermaid, tables and equations. Resize
the panes, turn sync scroll on or off, or open the full-screen comparison.
Edit the proposed Markdown and choose **Refine comparison** to send the
current draft and instruction to the configured model. Rewrites are limited
to 18,000 characters of original and draft text and 4,000 instruction
characters. STE proposals retain their evidence and are read-only until
review and application. AI responses are proposals, not saved changes.
Select **Apply to draft**, then save normally to create a recovery revision
with the original attachments and metadata intact. Discard abandons the
comparison. Changing view in the same document retains the proposal; leaving
the document prompts before discard. DEV-029B adds optional recovery and Save as new below. Selective change review, heading alignment and live rewriting are described below.


### Comparison recovery and Save as new (DEV-029B)

Choose **Keep a recovery copy in this browser tab** to opt in to reload
recovery. The current proposed Markdown (up to 200,000 characters), source
document ID, source revision, identity and checkpoint time are stored in
session storage for that tab. The original Markdown and STE evidence are
not separately stored. Recovery requires the same verified identity and
unchanged source revision, and expires on the next recovery attempt after
24 hours. This is not encrypted storage, server backup, cross-device or
closed-tab recovery; do not enable it on shared devices. Discard, saving
or turning recovery off removes the active checkpoint. STE proposals are
not eligible for recovery; the review must be performed again.

**Save as new** asks for a title and creates a separate note in the source
notebook and section, copying tags and the source URL. The server checks
explicit approval and the exact source revision. Existing documents,
revisions and attachment files remain unchanged. Attachment records are
not duplicated; Markdown links to the original attachments continue to
refer to the original files. Verify the library before retrying a copy
if a network or database error leaves its result uncertain.

### Selective comparison changes and heading alignment (DEV-029C)

In Compare, select **Changes** to review line-level additions, deletions
and modifications side by side. Keep or reject each contiguous change, then
select **Use selected changes**. This updates the proposed draft only;
the original remains unchanged until the normal Apply to draft and Save
actions. Review the rendered result because related Markdown changes
(such as a table or fenced block) may depend on one another. STE evidence
remains tied to its exact proposal, so selective editing is disabled for
STE proposals. Very large divergent ranges are grouped into a single
change to limit computation.

When both comparison panes show rendered Markdown, sync scroll aligns
unique matching headings in document order, interpolating between them.
Repeated, moved or unmatched headings are ignored; the original
proportional behaviour remains the fallback, including in source mode.


### Live rewrite generation (DEV-029D)

Ordinary rewrites and refinements stream the proposed Markdown into Compare.
The original remains read-only. The toolbar shows received characters (not
an estimated percentage), and preview is available after generation. Select
**Stop generation** to retain the received text. A failed or interrupted
generation is marked incomplete; inspect it for missing text, then explicitly
choose **Use partial draft** before applying it or saving as a new document.
If no text arrives, the previous comparison is retained. An opted-in
tab-local recovery copy preserves the incomplete marker.

The configured Ollama endpoint must support streaming. The browser stops
receiving immediately; cancellation of model work is best-effort and proxy
buffering can delay visibility. There is no automatic retry or model change.
Dedicated STE rewrites still complete the full review before showing a
proposal. The original and stored notes are unchanged without approval.


### Compare saved document history (DEV-029E)

Open a saved document and choose **Document history** beside the editor
mode controls. Select one of the latest 100 stored snapshots, then select
**Compare revision**. The left pane is the current saved document. The
right pane is an editable draft based on the selected historical body,
identified by its revision number. Use source or preview, synchronized
scrolling and **Changes** to select the content to recover.

**Apply to draft** updates the unsaved editor body only. Save normally to
commit the chosen content and preserve a snapshot of the pre-save version.
**Save as new** creates a separate document, and **Discard comparison**
leaves the current document unchanged. The current title, tags, location
and attachments are retained: this is a body comparison, not a full
metadata restore. Opt-in tab recovery retains the historical revision ID.

History contains existing snapshots, not every keystroke. The list
is metadata-only and loads one chosen body on request. Both bodies
must be at most 200,000 characters; long bodies are refused rather than
truncated. Save any edits before comparing and reload if the source
revision changed. Notes v2 history and full restore remain unchanged.


### Server draft recovery (DEV-029F)

With verified UDA owner access, open **Server draft recovery** beside
the editor modes. Select **Save recovery draft** to preserve the current
comparison on the server before closing the browser. Save again to update
it; replacement requires confirmation. Reopen the same saved document,
open Server draft recovery and choose **Recover draft**. A recovered
incomplete rewrite still requires explicit partial-draft approval.

One private checkpoint per document, up to 200,000 characters, is available
for 30 days while the original saved revision and owner scope remain
unchanged. No automatic saving, AI transmission, note changes or shared
draft access. STE evidence proposals are not eligible. Stale or expired
copies cannot be recovered automatically: explicitly replace or delete them.
A comparison discarded in the browser does not remove an explicitly saved
server copy. Use **Delete server draft** to remove it. Permanent note deletion
also removes the recovery file. Expiry is an access limit, not scheduled
physical deletion; delete expired copies when no longer needed.

Recovery files are private runtime state under `instance/comparison-drafts`;
they are not encrypted separately and are not included in the portable Notes
ZIP export. Include the directory in full instance backups. Recovery is tied
to the database namespace and verified workspace/owner; moving to a different
database path or adopting a private workspace may invalidate recovery.
Legacy unauthenticated Notes cannot use server recovery; tab-local recovery
remains available. No database schema changes are required.


### Compare two documents (DEV-029G)

Open the saved document that will receive changes. Select **Compare
documents** beside the editor modes, search by title and select the source
document. Archived documents are available; Trash and the current document
are excluded. Select **Load more documents** for further results.

The left pane is the current saved destination. The right pane is an
editable snapshot of the selected source, identified by its title and
document number. Use source or rendered preview, sync scroll and
**Changes** to select or reject individual line-level changes. The source
is never changed. **Apply to draft** updates the unsaved destination
body only; save normally to create a recovery snapshot. **Save as new**
creates a separate document without changing either original.

Both saved versions are checked before loading the source and the final
save checks the destination version. Later source changes do not modify
the copied draft. Each body must be at most 200,000 characters; neither
is truncated. Tags, names, notebooks, sections and attachments stay with
their original documents. Source links remain references: check them
before saving, because no attachment files are copied. Tab and server
recovery save the destination-bound draft body rather than the donor
identity or a live source link.

### Comparison integration acceptance (DEV-029H)

Use the [comparison acceptance procedure](docs/NOTES_COMPARISON_ACCEPTANCE.md) to test the combined comparison workflow in an isolated library. The loopback runner uses the real Notes HTTP endpoints, a synthetic streamed Ollama response and a simulated UDA prefix. Real UDA and model acceptance remains separate. AI output normalization preserves standalone fenced technical blocks.


### Inline equations (DEV-031)

In Notes v3 Markdown prose, write `\(P=VI\)` or `\(\frac{V}{I}=R\)` for a locally rendered inline equation. This works in the normal Preview and both comparison previews. Source remains editable and unchanged. Dollar signs remain ordinary text (for example prices), so dollar-delimited mathematics is not interpreted. Inline code and fenced code remain literal. The preview is limited to 100 inline equations per pane and 10,000 characters per formula. Recognised equations that fail to render retain their literal source; unmatched or oversized syntax follows normal Markdown parsing.

Notes v2 and quick Word, PDF and HTML exports retain inline delimited TeX as readable text. The AI capability registry documents these limitations.

### Formatted inline equation export (DEV-032)

Choose **Export → Formatted export…** and leave **Render Mermaid and equations (display and inline)** enabled. Notes can embed small equation PNGs within prose in HTML, Word and PDF. HTML alternative text and Word picture descriptions retain the literal delimited TeX; output is not a native editable equation. Existing display graphics and linked attachments take priority in the shared 16-graphic limit. Failed or oversized inline equations retain source after confirmation, and omitted or disabled graphics retain source. A fenced `math` block is preferable for large equations. No new service or container is required.


### Markdown formatting: strikethrough and definition lists (DEV-033)

Use simple single-line `~~superseded text~~` for strikethrough and the existing Markdown definition-list syntax for glossaries:

```markdown
Rated voltage
:   Voltage during normal operation.

Current
:   Flow of electric charge.
```

The shared preview and HTML/PDF exporters preserve the semantic formatting. Word uses native struck text and editable bold terms with indented definitions, not screenshots. Code and escaped tilde syntax remain literal. Exact Markdown stays unchanged; complex nested formatting and visual parity across all export engines remain subject to acceptance. Notes v2 uses the same sanitized Markdown renderer. No new package or container is required.


### Markdown task lists (DEV-034)

Use standard Markdown list syntax for checklists:

```markdown
- [ ] Inspect panel
- [x] Record result
```

Notes v3 displays these as labelled read-only checkboxes in normal and comparison previews. Both lowercase and uppercase X indicate completion. Nested and loose lists follow the existing Markdown parser. To change the state, edit the Markdown and save normally; preview controls do not mutate documents. Static HTML, Word, PDF and Notes v2 preserve legible text markers. No interactive exported form fields or separate task database are created. The AI assistant can use the same Markdown conventions.

### Markdown footnotes (DEV-035)

Use a named reference and its definition:

```markdown
Inspect the panel.[^inspection]

[^inspection]: Follow the approved inspection procedure.
```

Notes displays numbered superscript references and a **Footnotes** list in the shared preview and HTML, Word and PDF exports. Repeated references use the same number. Markdown remains authoritative; edit the source to change a note. These are static endnotes, not clickable cross-pane links or native Word/page-bottom footnotes. No new dependency or service is required.

### Extended inline formatting (DEV-036)

Use simple inline formatting in Markdown:

```markdown
==Check this== or <mark>Check this</mark>
<u>Underlined text</u>
H<sub>2</sub>O and x<sup>2</sup>
```

Preview and formatted HTML, Word and PDF exports preserve the text and supported formatting. Word uses editable runs with native underline, yellow highlighting and subscript/superscript. PDF styling depends on the rendering engine. Inline and fenced code remain literal. The highlight shorthand is a Notes extension for a single line; use explicit tags for subscript and superscript to avoid ambiguity with strikethrough, footnotes and TeX. Arbitrary tag attributes and custom styling are not supported. Markdown remains authoritative.

### Markdown callouts (DEV-037)

Start a Markdown blockquote with one of the five alert markers on its own line:

```markdown
> [!NOTE]
> Record the inspection result.

> [!WARNING]
> Follow the approved procedure before you start.
```

Also use `[!TIP]`, `[!IMPORTANT]` and `[!CAUTION]`. The shared preview and formatted HTML/PDF exports show labelled, colour-accented static callouts. Word uses editable, bold coloured labels and indented body paragraphs for block-level quotes. Unknown markers and ordinary quotes retain their existing rendering. Inline and fenced code remain literal. Complex nested layout, custom titles/styles and collapsible callouts are not part of this increment.

### Collapsible sections (DEV-038)

Use native HTML disclosure tags within Markdown. Add `markdown="1"` and blank lines around the body to render Markdown inside the section:

```markdown
<details markdown="1">
<summary>Technical reference</summary>

**Inspection notes**

- Record the result.
- Attach the supporting evidence.

</details>
```

Add the boolean `open` attribute to start expanded. Expand/collapse in preview is temporary and does not edit or save the document; rendering again resets to the source setting. Nested sections are supported. Formatted HTML, Word and PDF always include the expanded content (even if closed in preview), with static labels instead of disclosure controls. Code fences remain literal where shown as code. The built-in Markdown-in-HTML extension also interprets explicit `markdown` attributes on supported HTML containers; all output still passes the existing sanitizers. Arbitrary attributes, scripts, grouped disclosures, persistent expansion state and complex nested layout parity are not supported.

### Contents lists and print page breaks (DEV-039)

Put `[TOC]` on a standalone top-level line with blank lines before and after it. Notes generates a static hierarchical contents list from up to 200 top-level headings in document order. Only the first marker is interpreted. Empty headings are omitted and long entries are shortened without changing the heading source. Notes v3 preview and comparison have clickable entries scoped to their own pane; standalone HTML has local heading anchors. Word exports include a native TOC field with a cached linked list and internal bookmarks. In Word, use Update Field / Update entire table to recalculate headings and page numbers after opening or editing. The updated table uses Word Heading 1–6 styles, which may include nested headings or headings beyond the initial 200-entry limit. PDF exports include internal links and a hierarchical bookmark outline at actual rendered destinations. The PDF contents list does not print page numbers. Notes v2 retains a static list.

Put `[PAGEBREAK]` on its own top-level line between content blocks, with blank lines around it. Preview shows a labelled separator; Word/PDF and printed HTML begin the subsequent content on a new page. Leading, trailing and adjacent markers stay literal. Code, escaped syntax and markers inside lists/quotes remain literal. The original Markdown is unchanged.

### Document metadata (DEV-042)

Place simple YAML front matter at the beginning of the Markdown source:

```yaml
---
title: Panel inspection report
author: Gez
subject: Electrical inspection
description: Record of inspection results
keywords: inspection, safety
date: 2026-12-23
version: "2.1"
status: Draft
---
```

Use one lowercase key per line, a single text value (up to 255 characters), and a closing `---` line. Supported keys are exactly those shown; all are optional. Use ISO dates and comma-separated keywords; single quoted text and JSON-compatible double quoted text are supported. Nested YAML, arrays, tags/aliases, comments, duplicate keys and malformed or oversized headers are not interpreted; the whole block stays ordinary Markdown. Header limit is 4096 characters. No general YAML parser or new dependency is used.

The rendered preview and formatted documents show a property table. HTML also embeds metadata tags. Word sets native title, author, subject, comments, keywords, version and content status; PDF sets title, author, subject and keywords. Other supplied values remain visible in the table; the date is not used to falsify file creation/modified timestamps. The library title stays the visible export heading and note identity; the declared title is an exported file property. Metadata never changes note title, tags, access, owner, stored content or revision state. Markdown download preserves recognized front matter at the beginning and inserts the library title after it. Edit the Markdown source to change properties, or explicitly approve an AI proposal as usual.


### Built-in export templates (DEV-043)

Choose **Export → Formatted export… → Template**:
- **Standard**: existing classic blue layout, 11 pt body.
- **Corporate**: teal headings and pale teal table headers, 11 pt body.
- **Technical report**: neutral charcoal headings and grey table headers, 10 pt body.

Select a separate cover page if required, and optionally enter organisation/branding text and footer text (each limited to 60 printable ASCII characters for consistent offline PDF footer fonts). The cover uses the library document title, plus the branding text if provided; existing document properties and content follow on the next page. The preview remains source-based. Word uses editable native paragraph styles and table cells; PDF and HTML use fixed offline CSS. Word/PDF can repeat title headers and custom footers with page numbers; HTML shows a static footer and a cover page break when printed. Optional local corporate logo and cover metadata summary are available (see below). No imported template files or arbitrary CSS yet. Choices apply only to the requested download unless saved in the profile library. Quick exports retain the original Standard layout with no cover or custom branding.

### Saved export profiles (DEV-044)

Open **Export → Formatted export… → Saved export profiles**. Choose your layout, format, graphics preference, template, cover, branding and header/footer options, enter a name and **Save new profile**. Select a profile to apply its settings; **Update selected** replaces or renames it using the current options. **Set default** preselects that profile the next time Formatted export opens; **Clear default** restores Standard as the initial selection. Delete requires confirmation, and deleting the default clears it. Quick export never uses saved profiles.

Profiles are browser-local preferences scoped to the app's base path and confirmed Notes identity, not shared server storage or a security boundary. On a shared browser profile, local storage can be inspected; do not put sensitive information into branding/footer text or profile names. Only configuration is stored, not document IDs, content, attachments, rendered graphics, credentials or AI settings. A maximum of 30 profiles can be saved. If another tab changes the library, stale writes are rejected; reopen the dialog. Invalid or unavailable storage does not block ordinary formatted export and is not silently overwritten.

**Export profiles JSON** downloads the versioned settings file including any chosen default. **Import profiles JSON** accepts the validated version-1 through version-5 schemas (2 MiB maximum), confirms import, and merges without replacing any names (case-insensitive) or activating an incoming default. Conflicts or invalid settings reject the entire import. This is manual portability, not automatic server synchronisation or a full Word template file import. A separate server library is described below. Version-1 through version-4 profiles load with applicable defaults and are saved/downloaded as version 5 after migration. Version 3 supports explicitly saved corporate logos and the metadata cover summary. JSON can include logo images; confirmation is required before exporting a library containing logos.

### Custom export styling (DEV-045)

In **Export → Formatted export → Custom styling and preview**, override heading and table-header colours, choose the default, sans serif, serif or monospace font family, select 9–14 pt body text or the preset size, and set left/centre alignment for a separate cover page. Reset colour buttons restore the selected preset defaults. Custom colours are six-digit RGB only: headings must have at least 4.5:1 contrast with white; table header backgrounds must have at least 4.5:1 contrast with dark body text (#182536). The same validation is enforced in the browser, saved profile import and export API. Arbitrary CSS, remote fonts and template uploads are not permitted.

The live style sample shows the current title, branding, example body text/table and footer on a white document surface. It is an appearance sample, not full-document rendering or exact Word/PDF print pagination. The main Markdown preview retains the Notes theme. Word uses native paragraph styles and heading/table colours and standard installed font families; HTML/PDF use fixed generic font families, so exact fonts and line breaks may differ among formats. Existing code, callout and graphics-specific styles remain unchanged. Save these settings with a named export profile; older profiles migrate to default appearance without losing settings. Quick export is unchanged. The corporate logo can be selected per export or explicitly saved in a reusable profile. Use Print layout for full-document PDF preview.

### Print layout preview (DEV-046)

Save your document, then choose **Print layout** beside the editor modes, or **Export → Formatted export… → Generate print preview**. Select a saved profile or adjust the cover, colours, fonts, paper, margins, branding, headers, footer and graphics options. Generate the preview to see the actual saved document in the PDF rendering engine. Use Previous/Next page to inspect all pages (up to the existing 200-page PDF limit). Changes to layout options invalidate the displayed preview; generate again.

The preview is a read-only split dialog with settings on the left and a raster image of the current PDF page on the right. It uses the same revision-bound export pipeline, attachment scoping, graphics fallback confirmation, text/graphic completeness checks and PDF rendering as formatted PDF export. PDF download can reuse the same prepared graphics while the settings and document revision match; Word and HTML have different rendering engines and may differ in pagination. Each request rasterizes one page from a regenerated complete PDF at bounded size (1600 px maximum edge, 4 MiB PNG); no document or raster is saved to disk, browser profile settings or local storage. The displayed image is a temporary object URL; changing options hides the stale image, and closing the dialog releases it. Long documents may take time to regenerate per page. The ordinary Markdown preview and comparison workspace remain unchanged. No new dependencies or schema changes.

### Corporate logo and cover summary (DEV-047)

In Formatted export or Print layout, choose a local PNG or JPEG logo (up to 1 MiB, normalized edge up to 1200 px). The logo appears on the cover or first page in HTML, Word and PDF, including the actual PDF print preview. Select **Include metadata summary on cover** to show declared subject, author, date, version and status (each shortened to 80 characters for the cover; full properties stay in the body). The cover summary is reusable in saved profiles. The logo stays temporary unless you choose to save it in a profile. Neither is stored in the server database. Regenerate the print preview after changing either. No remote image fetch or arbitrary template upload.

### Reusable corporate branding (DEV-048)

Choose a logo and cover settings, tick **Include logo when saving profile**, then save or update a named profile and confirm. Applying that profile (including the default) restores the logo, cover summary and all its layout and appearance settings. Use **Reuse saved logo** to copy only the image from a profile without changing other settings. Deselect the include option or remove the logo before updating a profile to omit it. The version-5 profile JSON can include the image itself so portability works offline; confirm before transferring a library containing logos. No document content or attachment IDs are stored. The library is limited to 30 profiles and 2 MiB total serialized JSON; browser quota may be lower. Invalid images, conflicting names, stale writes or oversized imports must not overwrite the existing library. The server still independently validates and normalizes the selected logo on every export/preview. Browser-local storage is not a security boundary or server sharing mechanism.

### Cover layout variants (DEV-049)

With **Separate cover page** enabled, choose **Classic** (existing layout), **Compact** (reduced spacing, 18 pt cover title), or **Report** (30 pt cover title and accent rule). Optionally enter a cover subtitle, up to 60 printable ASCII characters. Combine with the existing logo, heading colour, alignment and declared metadata summary. Save the settings in a named export profile; version-1 through version-3 profiles migrate with Classic and no subtitle. The main Markdown content and preview remain unchanged; generate a PDF print preview to see the formatted page. Word and HTML can paginate differently. No custom CSS or Word template upload.

### Running headers and footers (DEV-050)

In Formatted export or Print layout, choose **Repeat corporate logo in header** to use the selected logo on each Word/PDF page (bounded to 60 x 14 pt). The existing cover/first-page logo remains. Choose **Reference, revision and status in header** to add a short line from saved front matter, for example:

```yaml
---
reference: ENG-001
version: 2.0
status: Draft
---
```

Set header alignment to left, centre or right; choose the standard split, centred or right-aligned footer. **Hide running header and footer on cover** omits running elements on the first page if a separate cover is selected; page numbering still counts the cover. Missing metadata or logo is omitted. Long running values are shortened, and the built-in PDF footer font replaces unsupported characters in advanced running text; full saved metadata/content remains in the body. Word uses native fields for page numbers. HTML keeps the static footer and does not repeat running headers. Settings are reusable in version-5 browser-local profiles (earlier versions migrate with defaults), with actual PDF print preview. No server storage or new dependencies.

### Server template library (DEV-051)

A verified UDA owner with an explicitly provisioned private workspace can open **Server templates** in Formatted export or Print layout and select **Load server templates**. Choose a template to apply its saved settings; enter a name to save a new template, or explicitly update/delete the selected template. Select the include-logo checkbox to persist the current logo; saving a server template requires confirmation. Copy browser profiles to the server, or copy server templates to this browser, only by explicit action; existing names are never overwritten. A server template does not change the browser default or the saved document. Reload before writing after a revision conflict. No automatic sync or active multiuser sharing.

The server has one bounded 30-profile/2 MiB version-5 library snapshot per provisioned workspace, with owner foreign key, opaque revision and modified time. Every write validates the complete configuration and actual logo; no remote fetch, document content, attachment IDs or executable templates are accepted. Unauthenticated, legacy and unprovisioned sessions cannot access the server library; ordinary browser profiles remain available. The server library is included in the owner backup ZIP and database backups. SQLite creates the table additively and PostgreSQL startup validates the previous schema before adding it; use a verified backup before deployment, rehearse SQLite/PostgreSQL copy when applicable. No production migration, container update or deployment is performed by this development.


### Reusable Markdown document templates (DEV-052)

Select **Home > New from template**. Choose a technical report, work procedure, meeting minutes or project status structure. Edit the Markdown, enter the required fields, review the generated source and confirm creation in the selected notebook or section. Use `{{field_name}}` for required single-line text; in YAML front matter, use the placeholder as the complete value. The title field is always required. Save up to 20 custom structures in browser storage for the current identity and app path, each up to 40 KiB, with a 256 KiB library limit. Update/delete explicitly; a stale library write is refused. Copy current editor text only after confirmation; attachments are not copied. Do not save confidential content as a browser template. These are content structures, not the separate export styling profiles. Server-managed content templates and AI-assisted authoring are not enabled in this phase.


### Private server document templates (DEV-053)

In **Home > New from template**, a verified UDA owner with a provisioned private workspace can load the private server content templates, then explicitly create, rename/update or delete a reusable Markdown structure. Select a browser or server template and save it under an unused name in the other library to copy it; existing names are not overwritten. A revision conflict requires a reload and reselection before updating. The server snapshot is private, bounded to 20 templates, 40 KiB per source and 256 KiB total canonical UTF-8 JSON, and included in the Notes backup ZIP. Existing notes and export layouts remain independent. The new table is additive for SQLite and PostgreSQL; verify a backup before production migration. Legacy and unprovisioned sessions retain browser templates only. No automatic sync, attachment copying, sharing, export-profile association or AI template authoring in this phase.


### Associate content templates with export profiles (DEV-054)

In **Home > New from template**, choose **Associated export profile**. Select a named browser profile or explicitly load server export profiles in a provisioned private workspace. This adds a source-controlled scalar such as `exportprofile: "server:Corporate report"` to the initial Markdown front matter. Removing the selection removes the association. Save the template explicitly or create a new document after reviewing its generated source. Existing document metadata and body are retained; invalid or unsupported front matter must be corrected before associating a profile. The field stays in Markdown and backup/revision history but is omitted from the printed property table.

Open **Formatted export** or **Print layout** for the saved document and use **Apply associated profile** to load its current settings after confirmation (load server profiles first when required). Existing defaults remain unchanged. Reference resolution is exact and scope-specific; a missing, renamed or unavailable profile does not silently select another. Browser references require an identically named profile on the current browser; server references can be resolved across devices by the provisioned owner. This is a live named reference, not a frozen layout or embedded logo. The profile name can contain printable ASCII except braces, up to 60 characters. Quick exports do not apply the association. No schema change or automatic AI authoring.
