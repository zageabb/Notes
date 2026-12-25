# Release Notes

## Unreleased

### Added

- Source-controlled named export-profile association in Markdown document templates, explicit scope-aware application in Formatted export and Print layout, no silent fallback or default changes.

- Private server Markdown content templates: explicit load/save/rename/delete and copy between browser and provisioned owner workspace, revision checks, backup and additive schema.

- Four built-in document structures and browser-local custom Markdown templates.
- Required fields, safe whole-value metadata quoting, generated source review and explicit new-document approval.
- Existing documents and attachments unchanged; server content-template sharing and AI authoring remain future work.

- Owner-only server template library for provisioned private workspaces with revision-bound writes, validated logo storage, explicit copy between server and browser, and additive database schema.

- Reusable running header logo, reference/revision/status metadata, header alignment and footer layouts, optional blank cover running elements, and version-5 profile migration.

- Classic, Compact and Report cover layouts with optional cover subtitle, version-4 profile migration and PDF print preview.

- Reusable corporate logos and cover summary in browser-local version-3 export profiles; restore full settings or reuse only the image, with explicit logo storage and portable JSON confirmations.

- Optional local corporate PNG/JPEG logo and document metadata cover summary for formatted HTML, Word, PDF and print layout.

- Full saved-document PDF print-layout preview with selectable page navigation and current export profile.

- Custom export heading/table colours, font family, body size and cover alignment, with live style sample and backward-compatible version-2 profiles.

- Browser-local named export profiles, editable defaults and validated JSON import/export without overwriting existing profiles.

- Standard, Corporate and Technical report formatted export templates with optional cover, branding and footer text.

- Bounded scalar YAML front matter with document property tables and native HTML/Word/PDF file metadata.

- Updateable native Word contents fields with cached links; PDF contents links and heading bookmarks.

- Clickable contents entries in v3 preview/comparison and standalone HTML exports.
- Static generated contents lists and explicit formatted-export page breaks.
- Expandable details/summary sections in preview; all content is expanded in formatted exports.
- Static Markdown callouts for Note, Tip, Important, Warning and Caution in preview and formatted exports.
- Safe inline underline, highlight, subscript and superscript in preview and formatted exports.
- Numbered Markdown footnotes in preview and formatted exports, as static endnotes.
- permanent note deletion from Trash, with confirmation and existing trash-first protection.
- notebook deletion controls; deleting a notebook moves its notes to Inbox rather than deleting them.
- Inbox is protected from deletion.

## v2.0.1 — 22 September 2026

### Changed

- AI Settings now provides explicit Ubuntu, Notes-host and Custom Ollama server choices.
- changing the server reloads the model list from that selected endpoint immediately.
- **Refresh models** uses the URL currently shown in Settings, even before saving.
- **Test AI** uses the currently selected server, model and timeout before saving.
- the AI pane header shows both the active model and Ollama server.

## v2.0.0 — 22 September 2026

Major rebuild of the original Notes Storage application.

### Added

- notebook/tag organisation, pinned notes, favourites, archive and Trash
- responsive resizable three-pane workspace
- Markdown preview, tables, fenced code and Mermaid diagrams
- SQLite FTS5 search with fallback search
- multi-format attachments with document text extraction
- autosave and visible save status
- revision history and non-destructive restore
- local Ollama settings/model discovery/generation testing
- current-note and all-notes assistant modes
- built-in review-first AI Skills
- Markdown note export and complete ZIP backup
- dark/light theme
- health endpoint and automated tests

### Changed

- `app.py` remains the launcher but now uses an application factory.
- default direct-run port is 5063 to match the registered Ubuntu deployment.
- the old database is migrated additively and existing notes are assigned to Inbox.
- Flask secret configuration is no longer hard-coded.
- image-only uploads are replaced by UUID-backed multi-format attachments; the legacy v1 image column remains readable for compatibility.

### Known limitations

- Mermaid is currently loaded by the browser from a CDN.
- semantic embeddings/backlinks are planned for v2.1.
- authentication/CSRF hardening is required before exposing Notes beyond the trusted LAN.
- complete backup export is implemented; package restore is planned for v2.1.
