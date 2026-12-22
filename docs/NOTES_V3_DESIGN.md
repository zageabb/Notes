# Notes 3.0 design and phased migration

Status: Phase 1 opt-in preview deployed 2026-12-21; Phase 1.1 merged, browser/deployment acceptance pending; Phase 1.2 merged with CI success; Phase 2A owner identity foundation in development.
Baseline: v2 commit `39006f3715f5bbfe68b2058383c0c052bcec2b9f`, preserved as `v2-rollback`.

## Product and architecture

Notes remains fast for personal notes while becoming a technical document workspace. React/TypeScript/Vite frontend plus existing Flask/API/SQLite, with an additive structured document model in a subsequent phase. Keep v2 Markdown authoritative during phase 1; do not change notes, attachments or database schema. The approved enterprise shell has workspace search, notebooks, documents, contextual ribbon, split source/preview and AI pane, plus dark/light theme. Later: a ProseMirror/Tiptap rich editor with stable node IDs, Markdown round-trip and explicit loss reporting. Markdown alone cannot store rich table spans, comments or concurrent state.

## Development increments and acceptance gates

| Phase | Scope | Required acceptance |
|---|---|---|
| 0 | Source audit; shared capability registry; rollback baseline | Provenance and licensing; versioned packages; no data mutation |
| 1 | React opt-in workspace, same v2 API | Build, tests, real browser root/UDA prefixed path, create/edit/reopen/search/attachments, v2 still works, rollback rehearsal |
| 1.1 | Notebook explorer, fixed viewport shell, independent scrolling, adjustable panes, optional sync and layout persistence | Paged metadata, expanded groups, source/preview and navigation scroll independence, browser preference reload and v2 fallback |
| 1.2 | Multi-file Markdown document import into selected notebook | Valid UTF-8 source preserved, no overwrites, atomic validation, searchable and editable, no migration; relative assets retained as links |
| 1.3 | Recursive notebook sections and documents, safe movement, rename, scoped import/search/AI | Additive migration, cycle rejection, attachment/history preservation, v2 fallback, backup/rollback |
| 2A | Opt-in UDA owner-only identity and cross-origin request boundary; no sharing | Proxy assertion, real peer, owner identity, route guards, browser/health/rollback acceptance |
| 2B.1 | Explicit owner-only private workspace adoption, stable account and membership | Idempotent transaction, no legacy fallback, note/section/attachment preservation, backup and restart acceptance |
| 2B.2 | PostgreSQL compatibility, offline copy and integration validation | SQLite regressions, PostgreSQL runtime tests and verified backup/cutover |
| 2B.3 | Workspace-scoped queries, membership, private/default ACL, CSRF | Unauthorised API, attachment, search, AI, export and background job tests; owner migration; no anonymous multiuser access |
| 3 | Structured editor, rich/Markdown modes, tables, code, assets, Mermaid/Graphviz, equations; Markdown capability registry and built-in Knowledge reference | Node-level edits; table rows/cols/merge/split round-trip; preserve unknown blocks; strict local rendering |
| 4 | Templates and export/import | Word editable tables; PDF page layout; HTML; PPTX editable diagrams where supported; equations/links/captions and source preserved; report unsupported elements |
| 5 | Dictionary management | Organisation/workspace/document scopes, terminology noun/verb meaning/POS, abbreviation expansion, import/export, review |
| 6 | STE Issue 9 assessment | Local authorised standard import; vocabulary word-by-word offsets, forms, POS and meanings, writing rules; procedural/descriptive profiles; manual review and no false certification |
| 7 | AI operations and proposals; permission-filtered Knowledge retrieval and source citations | Selected or complete docs, sections, attachments, tables, moves/merge/split/creation/deletion, dictionary operations, chunked context; approval-bound exact target/revision; no silent mutations or raw DB/filesystem writes |
| 8A | Script Studio and bounded Python-syntax document SDK | No arbitrary Python execution or dependency/container changes; immutable local preview, explicit digest approval, limits, scope, recovery, AI draft opt-in |
| 8B | General-purpose Python isolated runner | Approved rootless Podman image, staged copies, no default network, secrets/host paths blocked, quotas and logs; dry run and explicit approval before promotion |
| 9 | Sharing and controlled collaboration | Personal/shared workspaces, owner/editor/reviewer/viewer, groups and optional scoped/expires links, comments, revision review, locks/conflict prevention |
| 10 | Optional real-time collaboration | Self-hosted Yjs/Hocuspocus spike, authorised sync and persistence, recovery/conflict/ACL tests, AI proposals revalidated against revision |
| 11 | Production hardening and migration | Full backups and rollback tested; multiuser access isolation; browser/device acceptance; CI via ForgeBridge; separately approved deployment |
| 12 | Optional other consumer upgrades | Pin package versions and verify each consumer independently |

Phase 1 is a Markdown workspace, not a full rich editor, STE checker or multiuser system. No placeholders imply operational features.

## Reuse candidates

- `shared-capabilities`: experimental office-core registry and package policy. Verify licence/provenance and package parity before extraction; Notes is public and must not gain an inaccessible private build dependency.
- Olladex `backend/app/services/office_word.py`, `frontend/components/WordStudio.tsx`: Word table/format operations and UI.
- Context Studio `backend/app/services/{office,agent,changes,diagrams}.py`: staged changes and diagram rendering. No copied app governance; replace renderer no-sandbox assumptions with controlled isolation.
- Markdown Migration Studio `document_conversion.py`: conversions and editable Mermaid-to-PPTX, replace simplistic parsing and table placement; preserve original order.
- Mermaid Final `templates/canvas.html`: embedded editor, pan/zoom and source includes.
- Doc2MD converter and PackBridge: extraction/ingestion; LedgerOne: PDF formatting reference.
- ForgeBridge `forgebridge/executor.py`: rootless Podman execution pattern, not direct coupling to production CI worker.
- AI Spreadsheet: grid operations and undo; not a secure general-purpose runtime.

## Security, versions, data movement

All human edits use authenticated authorised APIs once phase 2 lands. User approvals apply to a concrete plan, document identities and revision/hash, not blanket access to unrelated data. AI/Python may prepare any operation on authorised content, subject to destination disclosure for external transfers. Snapshot before approved writes, stage generated files, validate output, journal and roll back. Rejected, expired and stale proposals never apply. Multiuser releases require transactional optimistic concurrency; phase 1's optional timestamp guard detects sequential stale saves only. Never market phase 1 as multiuser or internet-ready.

## Rendering and validation

Use a single document AST with stable identifiers and format-specific adapters. Preserve source for code, diagrams and math; locally bundle rendering engines. Treat source as untrusted and never execute displayed code. Word/PDF/HTML outputs use the same structured blocks, templates and caption/reference metadata. STE validates prose, headings, table cells, captions and optional diagram labels, excluding source code and identifiers by default. The official dictionary is not redistributed in the repository; users import an authorised copy, with issue/version recorded. Distinguish automated results, unresolved language judgments and custom terminology; no certification claim.

## Phase 1 decision

A non-destructive route `/v3` is served only if a local Vite build exists; v2 `/` remains unchanged by default. Users explicitly save, can insert Markdown tables, code and Mermaid, preview locally bundled highlighting/diagrams, query AI skills, review proposals bound to the original document and its exact draft. Saving an applied content/title proposal requests a forced revision. Existing v2 operations such as settings/history/restore remain available through the v2 link. No schema change, no migration on opening v3 and no new auth guarantee.

## Application Knowledge Library (DEV-004 / DEV-005)

The [Markdown cheat sheet](knowledge/markdown-cheat-sheet.md) is the first versioned built-in knowledge seed. It serves both contextual user help and assistant retrieval; it is not a claim of current feature availability. A versioned runtime capability registry governs authoring/preview/export guidance. See [development ledger](../DEVELOPMENT.md) for scope, requirements and acceptance gates.

Build a read-only packaged reference after phase 1 acceptance, then add curated personal/workspace/organisation articles after phase 2 permissions. Use one authorised read-only retrieval API for UI and AI, lexical/FTS5 first and optional local semantic retrieval later. Persist article versions, provenance, ownership, publication state, AI eligibility and relevant scope. Return exact section/version citations. Integrate approved dictionaries and locally authorised STE references but separate normative rules from informational articles. Treat retrieved text as untrusted reference data; preserve review-first AI proposals, offline non-AI use, permission isolation and tested v2 rollback. No new schema or runtime changes are included in this planning increment.

## Phase 2 identity boundary

See [Notes v3 identity and workspace access](NOTES_V3_IDENTITY.md). Phase 2A is opt-in and does not enable multiuser, alter UDA live configuration or change schema. Phase 2B is gated on workspace ACL and migration acceptance.

See [recursive section design and rollback](NOTES_V3_SECTIONS.md) for the prioritised Phase 1.3 increment.
