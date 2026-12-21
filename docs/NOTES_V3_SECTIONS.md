# Phase 1.3 — Recursive sections

The v3 explorer supports notebook roots, sections and documents. Sections may
contain other sections without a fixed schema depth; documents can be placed
directly at the notebook root or in any section. Section siblings have a manual
order; documents remain alphabetically ordered. Use the + Section control or
notebook/section action menu to create sections. Right-click or use the ellipsis
to rename and move documents, rename notebooks (except protected Inbox), and
create, rename, move, reorder or delete sections. Drag documents or sections
onto a notebook/section to open the Move dialog with the destination preselected.
The dialog also works without dragging and excludes the source section and its
descendants. Confirm the move explicitly. Moves/renames require saving an open
dirty draft first; normal metadata editing is saved with the document.

The database migration adds a section table and nullable section IDs to existing
notes and revisions. Existing documents are notebook-root documents, and note
IDs, attachments, content, search and revisions remain intact. A move between
notebooks updates all descendant sections and document notebook IDs (including
archive and Trash) inside one SQLite write transaction. Concurrent hierarchy
writers are serialized before validation. Document moves use the existing
revision timestamp guard and preserve attachment/history identity. Section
deletion is empty-only, including archived/trashed document checks. Existing v2
controls keep a document's section when saving in the same notebook, clear it
when intentionally moving that document to another notebook, and move the
entire hierarchy to Inbox when deleting a notebook. Revision restore uses the
recorded location only when still valid, otherwise the recorded notebook root
or existing location if the old notebook was deleted. Backup ZIP includes
section records and section IDs.

Search scope can be all notebooks, selected notebook or selected section
including descendants. Scoped search uses case-insensitive literal matching
of title/content/attachment text rather than global top-N FTS; ordinary global
FTS is unchanged. Section AI chat only reads a bounded set of up to 12 active
documents in the selected subtree, not the entire library; it does not claim
whole-section exhaustive context or apply moves/rewrites. AI structural
proposals/approval integration belongs to Phase 7. No new model calls are
made during structure mutations/import.

## Deployment / rollback
- Before promotion, take and verify a complete database and attachment backup;
  rehearse additive migration, idempotent restart and ZIP metadata on a copy.
- V2 **interface** in the new application remains supported and section unaware
  (flat notebook view). Use v3 to manage sections. Pre-1.3 code does not know
  how to maintain section relationships, so do not write with that old binary
  after creating sections. For a complete code rollback after section use,
  first export and back up the new database, then restore the pre-migration
  backup or reconcile any post-upgrade changes separately. Do not silently
  discard sections or newly authored notes.
- Keep default legacy authentication unchanged; owner gate still requires
  separate UDA activation acceptance. No added dependencies, CI image or
  deployment hooks. Phase 2B multiuser work remains paused.
- Independent browser acceptance: create nested sections, rename each item
  type, move document between sections, move parent with descendants across
  notebooks, reject descendant target, test drag/drop, reorder, empty/nonempty
  deletion, import into a section, scope search and mocked AI, preserve dirty
  draft, v2 fallback and rollback rehearsal.
