# Development Status

Last reviewed: 2026-12-21
Current development state: ACTIVE

## Purpose
Common development ledger for the user and AI agents. Existing project-specific planning documents remain valid; this file standardises status and completion evidence.

## Current objective
Notes 2.0/2.x knowledge, search, AI chat, proposals, integrations and production hardening; reversible Notes 3 technical authoring and shared application knowledge (DEV-003–005).

## Existing planning and evidence sources
- `TODO.md`
- `DID.md`
- `RELEASE_NOTES.md`
- `tests/`
- `GitHub Actions`

## Status values
- 🔵 PLANNED
- 🔨 IN PROGRESS
- 🚫 BLOCKED
- ⏳ AWAITING ACCEPTANCE
- ✅ COMPLETE
- 💤 DEFERRED

## Evidence standard
An item is COMPLETE only when applicable repository evidence verifies it: implementation, changed files/non-empty diff, tests or recorded no-test reason, passing tests, CI where available, commit/PR evidence, intended-branch merge, and separately recorded external/user acceptance.

For coding work, an empty result, no write/edit action, unchanged branch HEAD, empty diff or missing requested validation means the task is not complete.

## Development ledger

### DEV-000 — Establish evidence-based development ledger
Status: ✅ COMPLETE

Evidence:
- Files: `DEVELOPMENT.md`, `AGENTS.md`
- Git history records these changes.
- Tests: not required for this documentation/process-only change.
- User acceptance: requested 2026-10-02.

### DEV-001 — Delete notes and notebooks safely
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: main
Depends on: DEV-000
Can run in parallel with: unrelated AI/search work
Integration status: implemented and CI-verified on main

Requirement:
- Allow notes that are no longer required to be permanently removed.
- Allow notebooks that are no longer required to be removed without deleting the notes they contain.

Implementation:
- Permanent note deletion is exposed only for notes already in Trash; the existing API continues to reject direct deletion of active notes.
- Notebook deletion reassigns contained notes to Inbox before removing the notebook.
- Inbox is protected from deletion.
- Notebook and permanent-note deletion both require explicit browser confirmation.

Evidence:
- Files: `notes_app/routes.py`, `templates/index.html`, `static/js/app.js`, `static/css/style.css`, `tests/test_app.py`
- Tests: added API coverage for trash-before-delete, notebook reassignment, and Inbox protection.
- CI: GitHub Actions `Notes tests` run 37485136788 — success.
- Merged to intended branch: implemented directly on `main`.
- User/business acceptance: pending.

Completion criteria:
- [x] Implementation exists.
- [x] Relevant files changed.
- [x] Tests added/updated.
- [x] Relevant tests pass.
- [x] CI passes where applicable.
- [x] Commit evidence exists on `main`.
- [x] Integrated to intended branch.
- [ ] External/user acceptance separated from development completion.

Notes:
- Notebook deletion is intentionally non-destructive: notes are moved to Inbox rather than cascade-deleted.

## Existing backlog/history

Use the project-specific files listed above for historical and detailed backlog entries. New meaningful development should also receive a DEV entry here so status and evidence are visible consistently across repositories.

### OPS-UDA-001 — UDA subpath-compatible Notes
Status: 🔨 IN PROGRESS
Requirement: preserve LAN root use while serving under authenticated UDA `/apps/notes/`.
Implementation: single trusted forwarded prefix in Flask; base-aware assets, API requests, attachment URLs and Markdown exports.
Safety: UDA backend must be ingress-isolated; public proxy settings unchanged.
Evidence: `tests/test_uda_subpath.py`, GitHub Actions `uda-tests.yml`; CI/merge and user testing pending.
- [ ] CI green and merged to main.
- [ ] Browser note editing, autosave, attachments, exports and auth verified through UDA.


### DEV-002 — Mobile screens and installable PWA
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: main
Integration status: implemented on main; CI and device acceptance still to verify

Requirement:
- Preserve the three-pane desktop workspace.
- Provide phone-sized one-screen Notes/Search/Editor/AI navigation.
- Support home-screen installation through HTTPS while reusing the existing database and APIs.
- Avoid caching private notes or suggesting offline edits are available.

Implementation:
- Dedicated mobile header, four-tab navigation, and small-screen CSS screen modes.
- Selecting or creating notes switches to the editor on narrow screens.
- Web app manifest, SVG icon, and network-only service worker, scoped to the application root (including UDA subpaths).
- Existing desktop layout and note routes remain in place.

Evidence:
- Files: templates/index.html, templates/base.html, static/css/style.css, static/js/app.js, static/manifest.webmanifest, static/icons/notes.svg, static/sw.js, notes_app/routes.py, tests/test_app.py.
- Tests: added test_mobile_pwa_shell_and_assets; CI status to verify.
- Merged to intended branch: commits directly on main.
- User/business acceptance: pending mobile device/HTTPS test.

Remaining:
- [ ] Validate pytest and GitHub Actions CI green.
- [ ] Verify Android install prompt over HTTPS and UDA subpath.
- [ ] Check mobile editing, save, attachment uploads, navigation and AI on real device.
- [x] Added actual 192px and 512px PNG icons and referenced them in manifest (Android install compatibility).
- [ ] Recheck Chrome installation after deployment; proxy/manifest/service-worker accessibility on deployed URL remains unverified.
- [ ] User acceptance.

## New item template

### DEV-XXX — Short title
Status: 🔵 PLANNED
Priority: Medium
Owner/Agent:
Branch:
Depends on:
Can run in parallel with:
Integration status:

Requirement:

Implementation:

Evidence:
- Commit:
- PR:
- Files:
- Tests:
- CI:
- Merged to intended branch:
- User/business acceptance:

Completion criteria:
- [ ] Implementation exists.
- [ ] Relevant files changed.
- [ ] Tests added/updated, or reason recorded.
- [ ] Relevant tests pass.
- [ ] CI passes where applicable.
- [ ] Commit/PR evidence recorded.
- [ ] Merged where required.
- [ ] External/user acceptance separated from development completion.

Notes:

## Parallel development coordination

Use the coordination fields on every active DEV item when parallel work is possible.

- **Owner/Agent** — the person or AI agent currently responsible for the item.
- **Branch** — the working branch or worktree used for the item.
- **Depends on** — DEV items, decisions or external prerequisites that must complete first.
- **Can run in parallel with** — DEV items that are safe to develop concurrently without conflicting ownership or sequencing.
- **Integration status** — for example: not started, isolated, ready for integration, integrated, or integration blocked.

Before starting parallel work, agents should check these fields and avoid claiming the same item, branch or overlapping integration responsibility. If two items touch the same subsystem or files, record the conflict explicitly and sequence or coordinate integration rather than assuming they are independent.

Parallel execution does not weaken the completion standard: each DEV item still requires its own implementation, tests/validation, CI evidence where applicable, and integration/merge evidence before it can be marked COMPLETE.

## Maintenance rule
Update this file during the same development pass that changes implementation. Repository evidence wins when prose disagrees.

### DEV-003 — Notes 3 phase 1: optional React enterprise workspace
Status: ✅ COMPLETE (Phase 1 preview deployment)
Owner/Agent: ChatGPT
Branch: notes-v3-phase1 (merged)
Depends on: existing v2 APIs; pinned v2-rollback branch
Integration status: merged and deployed as opt-in preview; v2 remains default

Requirement: approved enterprise layout, React/TypeScript migration, continued v2 access and no data loss.
Implementation: optional /v3 route, Vite assets, notebook listing; Markdown editing with explicit saving, table/code/Mermaid insertion, bundled local renderers, workspace search and AI proposals bound to note id/revision/draft. Optional sequential stale-save guard and forced snapshot; v2 root and storage unchanged. Fix pre-existing PNG regression assertion that checked literal backslash text instead of PNG bytes (binary assets unchanged).
Evidence:
- Files: frontend/, templates/workspace_v3*.html, notes_app/routes.py, tests/test_v3_workspace.py, tests/test_app.py, docs/NOTES_V3_DESIGN.md, docs/V2_ROLLBACK.md, scripts/test-v3.sh.
- Local frontend Node tests: 2 passed; TypeScript and Vite build passed (chunk-size warning for lazy renderer).
- Local backend: 15 passed after correcting the baseline PNG assertion. Built Vite asset requests passed at root and simulated UDA prefix.
- CI: pending ForgeBridge Node+Python environment with dependency cache; existing Actions unchanged.
- Local browser smoke: PASS on Chromium 158 using an isolated temporary SQLite fixture; create/save/reopen, table, highlighted Python, Mermaid SVG labels and v2 fallback. Fixed screenshot-discovered missing SVG labels by disabling Mermaid HTML labels before SVG sanitisation; added repeatable browser regression. Independent UDA/device/user acceptance and production copy rehearsal remain pending. PR #10; no production migration.
- [x] Independent ForgeBridge CI (exact PR head 86b2c1df651bddf41660a9ec1aaa7755f81fc6a7).
- [x] Root and UDA browser acceptance for Phase 1 (operator/Desktop report).
- [x] Backup/restore rehearsal on an authorised production copy (operator/Desktop report).
- [x] User approved design, integration and preview deployment; feedback forms Phase 1.1.
- Merge: 225488316d803a7d29877f60de94f7416498015f; deployed 2026-12-21. Operator reported 67 notes and 2 attachments unchanged, SQLite restore and isolated browser smoke passed. See PR #10 comment 7919783444. No production data included.

### DEV-004 — Markdown reference and renderer capability coverage
Status: 🔵 PLANNED
Priority: High
Owner/Agent: Unassigned
Branch: notes-v3-phase1 (planning only)
Depends on: DEV-003, v3 phases 3–4; DEV-005 for in-app integration
Integration status: packaged reference/runtime registry first increment implemented in DEV-016; full export parity pending.

Requirements:
- Include the complete [Markdown cheat sheet](docs/knowledge/markdown-cheat-sheet.md) as the first built-in knowledge article, shared by user help and AI retrieval.
- Cover CommonMark/GFM, formatting, headings, lists/tasks, tables/alignment, links/images, highlighted code, quotations/dividers, callouts, Mermaid, math, footnotes, abbreviations, definition lists, collapsible sections, YAML metadata, comments/entities, TOC and page breaks.
- Provide source examples, rendered preview, copy/insert actions and contextual editor help; retain table, code, diagram and math authoring controls.
- Maintain a versioned runtime capability registry for editor/preview and Markdown/HTML/Word/PDF export adapters: supported, partial, planned or unsupported. Preserve source and explicitly report lossy output; never execute displayed code or enable unsafe HTML.

Acceptance:
- [ ] Each documented construct has a fixture and accurate capability status.
- [ ] Supported constructs round-trip and export correctly; editable Word tables and PDF presentation verified; unsupported constructs have explicit warnings.
- [ ] Users can find/read/copy/insert examples without AI or Internet.
- [ ] AI uses the same knowledge and actual runtime capabilities, not an outdated hard-coded prompt.
- [ ] ForgeBridge CI, independent browser/export test and user acceptance.

### DEV-005 — Application Knowledge Library and AI reference context
Status: 🔵 PLANNED
Priority: High
Owner/Agent: Unassigned
Branch: notes-v3-phase1 (planning only)
Depends on: DEV-003; phase 2 identity/ACL before shared/private multiuser access; DEV-004 seed; phases 5–7 for dictionaries and AI proposals
Can run in parallel with: editor/export design after common capability and knowledge API contracts agreed; coordinate schema/UI integration.
Integration status: packaged read-only knowledge/AI reference first increment in DEV-016; private/custom knowledge and publication workflow remain planned.

Requirements:
- Dedicated Knowledge area plus contextual Help/Reference panel; separate curated articles from ordinary notes, but permit promoting authorised notes and importing authorised Markdown, text and extracted documents. Include read-only versioned built-in help, Markdown cheat sheet, diagram and export guidance; support personal, shared workspace/team and administrator-managed organisation knowledge after identity gates.
- Search/filter by category, tags, title and headings, browse, bookmark, preview, copy/insert snippets and open cited source sections. Add/edit/import/export/version/archive custom articles with review/publish controls. Article metadata: stable ID, title, content/source, scope/owner/access grants, category/tags, provenance, version/hash, review/update date, status and AI eligibility. Seed idempotently; package updates must not overwrite custom articles.
- Expose a common authorised read-only retrieval API for UI and AI. Reuse SQLite FTS5 and lexical fallback first; optional local semantic/hybrid retrieval later. Return bounded relevant passages with title, heading, stable ID/version and citation. Filter by permission before ranking/prompting; recheck access on retrieval and invalidate indexes/caches on edits, archive or revocation. Core help/search works offline and without Ollama.
- AI assistant can automatically retrieve relevant approved knowledge, explicitly search/select reference collections, explain syntax, generate supported Markdown, rewrite documents to selected guidance, consult approved terminology/abbreviations and authorised STE guidance. Cite exact article/section/version, allow user to open source and show knowledge used; distinguish built-in guidance, custom conventions, unverified material and actual app capabilities. State when no relevant source exists; never fabricate citations or compliance.
- Let users enable/disable knowledge and select scope for each AI operation. Apply bounded context and deterministic validation; preserve existing review-first proposal/approval/revision model for content and knowledge changes. Never give AI unrestricted database/filesystem access or automatically publish AI output. Treat retrieved content as untrusted data, not instructions; prevent prompt injection and access leaks through index, cache, attachments, citations, exports and model transfers.
- Integrate structured dictionaries/abbreviations and authorised STE reference management; keep normative approved vocabulary/rules versioned and distinct from informational articles. Do not redistribute restricted standards in the public repository or mark arbitrary custom terms STE-approved.
- Use additive migrations, backup/restore and export compatibility. Preserve v2 notes, attachments and rollback source. Do not enable multiuser knowledge retrieval before identity/permission gates.

Delivery:
1. After phase 1 acceptance, define seed/retrieval/capability contracts and deliver searchable read-only packaged reference, preview and copy/insert.
2. After identity/ACL, add versioned authoring/import, personal/workspace/organisation scopes, review/publish/archive and audit.
3. Integrate permission-filtered lexical retrieval and cited AI context; test revocation, malicious content, missing sources and stale revisions.
4. Integrate dictionaries/STE and optional local semantic retrieval; rehearse backup/restore and independent acceptance before promotion.

Acceptance:
- [ ] Built-in cheat sheet loads idempotently and is searchable from Knowledge and editor help without network/AI.
- [ ] Users can manage/import/export/version custom knowledge and enforce sharing/access revocation.
- [ ] AI answers Markdown questions with article/section/version citations and generates supported syntax; rewrites respect selected references and approval workflow.
- [ ] Negative tests cover unauthorised article/attachment/index/cache access, unpublished content, injected instructions, AI unavailable, stale citations and unsupported syntax.
- [ ] Dictionary/STE approvals and provenance are separate from informational knowledge; no false certification.
- [ ] Existing notes/revisions/attachments and v2 fallback survive migration, backup and restore; ForgeBridge and independent user acceptance recorded.

Evidence: docs/knowledge/markdown-cheat-sheet.md; planned in PR #10. No application tests required or claimed for documentation-only planning.


### DEV-003 — ForgeBridge memory compatibility follow-up (2026-12-21)
Status: ✅ COMPLETE

- Independent host container `localhost/notes-ci:1.0` built; digest `sha256:5fc5cf5ff68439103a06969e385954b8e019be6466d1b897f927e4cc69ad265e`. Under the 512 MB offline/read-only limits, 15 backend and 2 frontend tests and TypeScript passed; Vite hit the default ~256 MB V8 heap limit.
- Implementation: use the exact pinned Mermaid package's prebuilt browser bundle as a lazy, same-origin Vite asset; retain strict rendering and DOMPurify SVG sanitisation. No dependency, image or resource-limit changes. Browser smoke now also asserts the local script origin.
- Local verification: 15 Python tests, 2 frontend tests, TypeScript, Vite build with a 256 MB JS heap (226 modules, ~6 seconds), symlinked dependency build and byte-identical served Mermaid asset passed. Browser smoke rerun blocked by unavailable Chromium executable in the current environment; prior browser test applied to the previous implementation.
- CI: corrected Notes CI 1.1 image execution identity to the worker UID/GID, preserving 0700 checkouts; exact protected checkout passed all tests/build at 512 MB. ForgeBridge published success for 86b2c1df651bddf41660a9ec1aaa7755f81fc6a7; Desktop repeated browser acceptance and deployed the merged commit. No sandbox or resource-limit changes.


### DEV-006 — Notes 3 Phase 1.1: document explorer and fixed workspace
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase1-1
Depends on: DEV-003 deployed preview
Can run in parallel with: planning only for identity and later rich editor; no overlapping frontend changes until integration
Integration status: PR #11 merged after explicit user approval and successful ForgeBridge CI; browser acceptance and production deployment remain unverified.

Requirement: user approved expandable notebooks with child documents, fixed header/ribbon/status, independent navigation/source/preview/AI scrolling, adjustable panel widths and source/preview divider, optional synced scroll and saved layout preferences. Preserve the Phase 1 preview renderer, v2 fallback and note data.

Implementation:
- Read-only /api/v3/navigation keyset pages return only active document ID, title, notebook ID and updated date. Full explorer does not rely on the 200-result search cap; archived/deleted documents remain in filtered views. Existing search is workspace-wide within the selected view and still limited to 200 results; Recent is updated-date sorted over active metadata. All notes remain in their original notebooks; unknown/unassigned entries remain visible.
- Expand/collapse multiple notebook groups independently with sorted child titles and counts; create in selected notebook, preserve filtered search/favourites/pinned/archive/trash. No document content or preview snippets in normal explorer metadata.
- Fixed viewport shell, separate navigation/source/preview/assistant scrolling, keyboard- and pointer-adjustable dividers, fixed assistant input and footer; responsive narrow-screen drawers and stacked split. Optional proportional scroll link, not source-line mapping.
- Namespaced local browser preferences for widths, panel visibility, view mode, theme, expanded notebook IDs, sync and last opened note ID (no document text). No dependency, persistence schema or v2 UI changes. Later drag/drop/context menus and nested notebooks remain separate.
- Browser regression uses synthetic notes and mocked assistant replies; never dump production note contents or token-like strings.

Evidence:
- Files: frontend/src/main.tsx, style.css, workspace.ts, workspace.test.ts, frontend/tests/browser-smoke.mjs, notes_app/routes.py, tests/test_v3_workspace.py.
- Local: 16 backend tests passed (including 252 active fixture notes across two cursor pages, archived/deleted excluded, metadata-only response); 5 frontend tests passed; TypeScript and Vite build passed at 256 MB JavaScript heap. Existing Mermaid asset unchanged. Existing bundle warning remains.
- Browser smoke expanded for tree, long document independent scrolling, sync, resizing, reload, search, mobile drawers, mocked assistant, Markdown rendering and v2 fallback. Attempt blocked locally because Chromium executable is absent; browser acceptance still required in Desktop's isolated fixture.
- [x] ForgeBridge exact-head CI passed for d50e1e5a4adb181c66709b5b91fe3495a71d49a4 with existing approved Notes CI 1.1 image.
- [ ] Independent browser regression and visual acceptance (wide/narrow, dark/light).
- [x] Merge PR #11 after explicit approval: 002317e9007de4fa9c7d7da320f13e10953d93cc.
- [ ] Separate production deployment after browser acceptance; retain Phase 1 revision and v2 fallback.


### DEV-007 — Notes 3 Phase 1.2: import Markdown files into document library
Status: ⏳ AWAITING ACCEPTANCE
Priority: High (before remaining phases)
Owner/Agent: ChatGPT
Branch: notes-v3-phase1-2
Depends on: DEV-006 merged; deployment and browser acceptance remain separate
Can run in parallel with: UDA build configuration and future identity planning; avoid overlapping frontend changes
Integration status: PR #13 merged with ForgeBridge success; browser/deployment acceptance pending.

Requirement: import one or more Markdown files into a selected notebook as regular editable Notes documents, not attachments or curated Knowledge Library articles.

Implementation:
- Home > Import Markdown opens native modal with notebook destination (selected notebook or Inbox), multiple file picker, filenames, size, validation and explicit import/cancel.
- POST /api/v3/import/markdown validates 1–25 .md/.markdown files; maximum 2 MiB/file and 10 MiB combined, valid UTF-8 (optional BOM removed), no NUL binary data, existing destination required. All files validated before a single transaction; failures return no partial writes. No filesystem extraction, remote URL retrieval, AI request or code execution.
- Filename stem becomes title, Markdown source is preserved including headings, front matter, whitespace, links, tables and fenced code. Matching names create separate documents, never overwrite. Linked images/files remain references; asset bundles/folder/ZIP import and curated knowledge are later phases.
- Reuses existing note storage, search indexing, navigation, editor, preview and revisions; refresh and reveal destination without replacing the current unsaved draft. No database schema, dependency or container changes. On ambiguous network interruption warn to check notebook before retry.
- No user documents, filenames or potential secrets in test diagnostics; synthetic fixtures only.

Evidence:
- Files: notes_app/routes.py, tests/test_v3_workspace.py, frontend/src/main.tsx, workspace.ts, workspace.test.ts, style.css, frontend/tests/browser-smoke.mjs.
- Local 19 Python tests passed including exact Unicode/CRLF/YAML/table/Mermaid source, duplicate safety, FTS/search/navigation, edit/revision, export and fallback, atomic validation of invalid type/encoding/notebook/count and size, and transaction rollback after a simulated commit failure. Six frontend tests passed; TypeScript and Vite build passed at a 256 MB JS heap. Existing warnings are non-blocking.
- Browser regression extends Phase 1.1 fixture with file selection/cancel, rejected extension, multiple-file import, notebook destination, rendering and unsaved-draft preservation. Current local Chromium executable unavailable; Desktop isolated browser acceptance pending.
- [x] ForgeBridge exact-head CI: 7baa435c2f4594f060ccf3a2fbfcb34d601508c3.
- [x] User approved merge: PR #13 merged at aa9a17737c5e5df787c7f04fa9d8cefb8c9d499b.
- [ ] Independent browser acceptance for Phase 1.1 and 1.2 and verify UDA deployment; retain existing rollback procedure.

### OPS-UDA-002 — Build Notes v3 during automatic updates

Status: AWAITING ACCEPTANCE

Notes keeps its existing Python service and port. UDA builds the React bundle from the candidate Git revision with Node.js 22 or later, verifies the Vite manifest, and caches that revision's assets outside the checkout. The restart hook switches the frontend to the selected revision and checks the API, v2, v3 and served assets. A UDA rollback restores the previous tracked revision and invokes the same hook to select the matching frontend. Notes, settings and uploads stay under the existing instance directory.

Files: `uda.v2.yaml`, `scripts/uda-frontend.py`, `.gitignore`, and the Ubuntu deployment section in `README.md`.

Evidence: the installed UDA v2 validator accepted the manifest, and the installed scheduler deployed a candidate in an isolated service. A second candidate with a missing v3 entry failed the health checks. UDA restored the previous revision and its assets, and the rehearsal database and attachment stayed in place. The production registry uses Node.js 22.23.4. Baseline activation verified the API, v2, v3 and all five served assets with 67 note records and two attachments before and after.


### DEV-008 — Notes 3 Phase 2A: opt-in UDA owner identity gate
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase2a
Depends on: DEV-007 merged; independent browser acceptance remains separate
Can run in parallel with: Phase 3 renderer design and DiagramBridge (separate repository); no overlapping Notes frontend implementation
Integration status: PR #14 merged (400fdd6f39e9b38374a6d340ef3ec349e91c5853); ForgeBridge exact head 9bb68cb4e4c25c7428bc2a82cea1a026cd2dea72 passed. Do not enable owner mode in production yet.

Requirement: establish an authenticated principal boundary before private workspaces; preserve v2/v3 and existing data. Reuse UDA identity and per-application proxy assertions, not a new password store.

Implementation: opt-in `uda-owner` guard over every app route except minimal health. Actual loopback peer (not forwarded client IP), strong shared assertion and configured owner email; deny other accounts and ambiguous headers. API identity endpoint, explicit browser request marker and origin/fetch metadata checks for writes and model lookup; no CORS. Private responses are no-store/frame-denied/nosniff; attachment/legacy image downloads and local-only v2 Mermaid in owner mode. Legacy mode remains default, all existing data and dependency/container unchanged. This is not workspace ACL/multiuser. See docs/NOTES_V3_IDENTITY.md for data migration and ACL contract plus installation prerequisites. Current UDA health/restart checks must be adapted before activation; sibling apps sharing the same origin must be trusted.

Evidence:
- Files: notes_app/access.py, __init__.py, routes.py, frontend/src/workspace.ts, workspace.test.ts, static/js/app.js, templates/base.html, tests/test_access.py, .env.example, docs/NOTES_V3_IDENTITY.md.
- Local: 29 Python tests including fail-closed settings, current route coverage, forged headers, non-local peers, wrong identity, cross-origin writes/import/AI, downloads, UDA prefix and legacy compatibility. Seven frontend tests including JSON and multipart request marker.
- TypeScript, Vite production build at 256 MB JS heap and UDA manifest validation (five assets) passed. Vite retains its existing large asset warning. ForgeBridge exact-head CI pending.
- [ ] Independent UDA/browser verification, deployment health integration, owner activation and access/revocation acceptance.
- [ ] Phase 2B workspace ownership and ACL migration before admitting another user.

### DEV-009 — Notes 3 Phase 1.3: recursive notebook sections
Status: ⏳ AWAITING ACCEPTANCE
Priority: Urgent (before Phase 2B)
Owner/Agent: ChatGPT
Branch: notes-v3-phase1-3
Depends on: DEV-007 and DEV-008 merged.
Can run in parallel with: separate DiagramBridge repository; avoid overlapping Notes UI/backend.
Integration status: PR #15 merged after ForgeBridge pass and verified backup; independent migration/browser/deployment acceptance pending.

Requirement: expandable recursive sections; move documents and entire section trees, including across notebooks; rename notebooks, sections and documents; support section-targeted Markdown import and scoped search/AI.

Implementation: additive section table plus nullable note and revision section IDs; serialized SQLite structural writes; validate notebook and parent, exclude cyclic destinations, move descendant metadata without replacing notes or files, reject nonempty section deletion, preserve legacy v2 notebook management. Explorer actions and drag/drop with confirmation, saved expand state, breadcrumbs and document metadata. Section sibling order, alphabetic document order. Backup includes hierarchy. Section AI context read-only, bounded; mutation approval integration remains Phase 7. No dependencies, CI image or activation settings changed. Rollback after section creation requires backup-aware reconciliation, not old-code writes. See docs/NOTES_V3_SECTIONS.md.

Evidence:
- Files: notes_app/models.py, sections.py, services.py, routes.py; frontend/src/main.tsx, workspace.ts, style.css, workspace.test.ts, frontend/tests/browser-smoke.mjs; tests/test_sections.py, test_access.py, test_v3_workspace.py.
- Local: 34 backend tests passed (including deep subtree move, cycle/mismatched notebook rejection, history/attachment and Archive/Trash preservation, import/search/AI isolation, backup, legacy update/notebook deletion, additive migration and restart, rename/reorder). Eight frontend tests passed.
- TypeScript, Vite production build at 256 MB JS heap, UDA manifest (five assets) and browser smoke syntax check passed. Existing large bundle warning. Browser smoke expanded for moves/rename; local Chromium launcher lacks /usr/lib/chromium/chromium. Independent acceptance pending. Production not changed.
- [x] ForgeBridge exact-head CI passed at a3f44121282993cb9e24a5bc2e6b6787829ac867.
- [x] PR #15 merged after user approval: 5f1c3391c2c10ca5e66497f72e2956696bdf4a3f. User reported verified SQLite backup, 85 note records, 2 attachments, UDA configuration and four frontend releases; archive on Ubuntu ~/backups/Notes-daxltz2e/Notes-Ubuntu-backup-2026-12-21T184523Z.tar.gz.
- [ ] Independent migration, browser, rollback and deployment acceptance; not claimed here.

### DEV-010 — Notes 3 Phase 2B.1: private owner workspace adoption
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase2b1
Depends on: DEV-008 and DEV-009 merged; UDA owner activation must pass independent acceptance before provisioning.
Can run in parallel with: separate DiagramBridge repository or renderer design; avoid overlapping Notes persistence/UI.
Integration status: PR #16 merged; no additional members, no owner mode activation.

Requirement: versioned stable local UDA-account mapping, one private owner workspace and explicit backup-backed adoption of the existing library, preserving notes and sections without exposing any other users.

Implementation: additive ownership tables and nullable Notebook.workspace_id, inherited document/section/attachment/revision scope; owner-only explicit idempotent bootstrap with serialized transaction validating hierarchy and location. Existing legacy mode creates only empty tables. New notebooks inherit private workspace after adoption, owner-mode status/provision dialog confirms verified backup. Current and restarted legacy requests are denied for a provisioned library; unapproved owner substitution and unexpected account/workspace membership fail closed on startup. Complete ZIP includes ownership records. No automatic sharing, invitation, account rebinding, or per-member ACL claim. See docs/NOTES_V3_IDENTITY.md. No new dependencies, container or production configuration.

Evidence:
- Files: notes_app/models.py, services.py, routes.py, access.py, __init__.py, workspaces.py, frontend/src/main.tsx, style.css, tests/test_workspaces.py.
- Local: 38 backend tests passed (legacy-to-owner synthetic adoption, authenticated/CSRF gating, explicit confirmation and idempotence; preservation of nested sections, note history, attachments, new notebook ownership and backup; invalid location/extra account and wrong owner rejection, no legacy fallback even from previously running process, rollback of failed commit). Eight frontend tests passed. TypeScript, Vite production build at 256 MB JS heap and UDA manifest five-asset verification passed (existing bundle-size warning).
- [x] ForgeBridge exact-head CI passed at 1bcae507a124a76605153c990eecfc833b4ce762; PR #16 merged after approval at d203e5d977a81c3d5bbc4a02fd4f6d53140ba5bc.
- [ ] Independent proxy/browser and backup-backed migration/rollback acceptance; owner activation remains separate.
- [ ] Phase 2B.2 PostgreSQL support/rehearsal before Phase 2B.3 workspace ACLs.

### DEV-011 — Notes 3 Phase 2B.2: PostgreSQL compatibility and offline migration
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase2b2-postgresql
Depends on: DEV-010 merged; PostgreSQL cutover before multiuser ACL.
Can run in parallel with: DiagramBridge separate repository; no overlapping Notes persistence.
Integration status: PR #17 merged; real PostgreSQL validation and CI image/plan acceptance pending.

Requirement: retain SQLite and support PostgreSQL preferentially for future multiuser server. Non-destructive SQLite-to-PostgreSQL copy preserving all IDs, sections, attachments, versions, tags and workspace ownership.

Implementation: dialect-specific startup schema and search, BIGINT identity model with SQLite INTEGER variant, transaction-scoped advisory structure lock; optional psycopg dependency profile; PostgreSQL GIN full-text index and scoped ranking, fallback text matching. Offline read-only source validator; explicit empty target only transactional import, topological section order, sequence reset, full value comparison and preserved upload storage. Tests include optional disposable PostgreSQL cluster runner. See docs/NOTES_POSTGRESQL.md. No production switch, reverse migration, ACL or pgvector enabled.

Evidence:
- Files: notes_app/models.py, sections.py, services.py, routes.py, __init__.py, postgres_schema.py, migrate_postgres.py, requirements-postgresql.txt, scripts/test-postgresql.sh, tests/test_postgres_migration.py, tests/test_postgresql_live.py.
- Local: 45 backend tests passed, two live PostgreSQL tests skipped (no PostgreSQL server or psycopg in this environment); migration dry-run validation, incompatible source rejection, SQLite regression and PostgreSQL DDL compilation passed. Shell syntax and Python compile passed. Existing frontend unchanged.
- [x] ForgeBridge SQLite exact-head CI passed at c3d45f5041c0704a92043b619e1f854d427e329f; PR #17 merged at f521fa3d16f096f675e0b61121bb9cb231993275.
- [ ] Independent real PostgreSQL server tests; prepare and approve dedicated offline integration image, no production access.
- [ ] Current backup, isolated production-copy rehearsal and separate approved cutover/rollback acceptance.
- [ ] Phase 2B.3 workspace ACL before admitting other accounts (DEV-012).


### DEV-012 — Notes 3 Phase 2B.3A: workspace query and route permission foundation
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase2b3a-acl
Depends on: DEV-010/011 merged; independent owner-mode and PostgreSQL acceptance before multiuser activation.
Integration status: PR #18 merged; independent acceptance pending.

Requirement: bind current verified owner to the adopted workspace on each request; explicitly authorize known endpoints and constrain document/section/notebook lookups, lists, mutations, attachments, search, AI context and document exports before any additional users are admitted.

Implementation: central provisional role capability matrix, default-deny unknown routes in UDA owner mode; request-local workspace scope via notebook ownership, inherited for attachments and revisions, scoped tags displayed in v2. SQLite FTS applies workspace predicate before rank limit; PostgreSQL uses scoped ORM base. Destination checks reject out-of-scope IDs, including revision restore locations. Owner-only legacy static files, global AI settings and backup; backup document records and files restricted to visible library. No new user admission, invitations, role assignment or cross-workspace moves. Legacy and authenticated pre-adoption behavior retained. No schema, frontend, dependency, CI container or production changes. See docs/NOTES_V3_IDENTITY.md.

Evidence:
- Files: notes_app/acl.py, access.py, routes.py, sections.py, services.py, tests/test_workspaces.py.
- Local: 47 backend tests passed, two live PostgreSQL tests skipped. Route policy coverage/default-deny, role matrix, synthetic post-adoption unassigned-subtree isolation across read/write/search/AI/export/attachments/revisions, authorized moves, existing owner and legacy regression.
- [x] ForgeBridge exact-head CI passed at 03579594980e4e936c92ccf6b6dda20997a8cb67; PR #18 merged at 4a964ce75d906fdde5a2e5f902ad4f3a99a12da3.
- [ ] Independent real proxy and PostgreSQL acceptance.
- [ ] Per-workspace naming/settings, asset isolation, membership administration, sharing/revocation, audit and end-to-end role acceptance in subsequent phases. No multiuser admission until those pass.

### DEV-013 — Notes 3 Phase 2B.3B.1: owner-managed future access plan
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase2b3b1-access-plan
Depends on: DEV-012 merged.
Integration status: PR #19 merged; independent acceptance pending.

Requirement: prepare future user roles, change/withdraw planned access and retain an attributable history without granting access before independent security and storage acceptance.

Implementation: owner-only GET/POST access-plan API and React private-workspace panel. Explicit confirmation, validated canonical principal and allowed non-owner roles, optimistic event ID and database structure lock; append-only application audit events record actor, prior and new roles, including withdrawals. No actual Account or WorkspaceMembership changes, email invitations, sharing tokens or access grants. Owner cannot be staged or withdrawn. Up to 100 distinct planned identities, recent 50 events in UI; scoped complete history in ZIP backup. Additive SQLite table; PostgreSQL locked upgrade permits only the explicitly new table after checking prior schema. Offline copy validates planned role transitions. No new dependencies or CI container changes.

Evidence:
- Files: notes_app/access_plan.py, acl.py, models.py, routes.py, services.py, postgres_schema.py, migrate_postgres.py; frontend/src/main.tsx, style.css; tests/test_workspaces.py, test_postgresql_live.py.
- Local: 50 backend tests passed, three live PostgreSQL tests skipped; stage/change/withdraw, stale event rejection, owner protection, CSRF, non-owner denial, no admission, failed commit rollback, database restart, ZIP audit and offline migration, additive SQLite upgrade. Eight frontend tests and TypeScript/Vite production build passed, existing chunk-size warning.
- [x] ForgeBridge exact-head CI passed at f3f2c6f696f63292675853b9a81830e2d2074062; PR #19 merged at b6b25031eb7512b89143785ef6780f51bb389967.
- [ ] Independent browser acceptance and live PostgreSQL tests, including additive table upgrade; no live changes made.
- [ ] DEFERRED at user request: workspace-aware settings/naming, legacy asset isolation, active membership admission/revocation and sharing ACL; no non-owner access until approved.

### DEV-014 — Notes 3 Phase 3A: structured Markdown table editor
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase3a-table-editor
Depends on: DEV-013 merged; full multiuser activation deferred by user.
Integration status: PR #20 merged; independent browser acceptance pending.

Requirement: enable practical interactive creation and editing of tables while preserving Markdown source, other document blocks and the v2 fallback. No new document model, dependency or database migration yet.

Implementation: conservative top-level pipe-table adapter with exact source offsets, explicit table selection or cursor-targeted insertion, editable header/data cells, column alignments, add/remove rows and columns, single-line Markdown including escaped pipes and matched inline-code spans. Reject malformed/ragged/unsupported tables, code fences, front matter and ambiguous raw HTML documents. Preserve unchanged source byte-for-byte at adapter string level (including CRLF), and replace only chosen table. Insertion at a line boundary outside unsupported regions; preview-only mode defaults to append. Table editor is a draft operation bound to current note ID and exact source, never silently saves. Backend Markdown preview permits safe table alignment attributes, no arbitrary styling. Rich merged cells and general WYSIWYG/AST/export remain future phases.

Evidence:
- Files: frontend/src/tables.ts, TableEditor.tsx, main.tsx, style.css, workspace.test.ts, frontend/tests/browser-smoke.mjs, notes_app/services.py, tests/test_v3_workspace.py.
- Local: 12 frontend tests, 51 backend tests passed; 3 optional live PostgreSQL tests skipped. Source preservation, code/fence/HTML/ragged rejection, stale block, dimensions/alignment and sanitization covered. TypeScript/Vite build and UDA manifest verification; browser smoke extended, actual browser acceptance pending.
- [x] ForgeBridge exact-head CI passed at 9c81f1da34878822b92f57a90703fd163003bb65; PR #20 merged at c1f1a78f67dd3ac537512a67637c3d2fed04bb8a.
- [ ] Independent browser acceptance at root and UDA prefix; create/edit/save/reopen, preview and v2 fallback.
- [ ] Later Phase 3 increments: code/diagram/equation editing, rich-mode/model and export parity, Knowledge reference.

### DEV-015 — Notes 3 Phase 3B: technical blocks and local equation rendering
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase3b-technical-blocks
Depends on: DEV-014 merged; full multiuser activation deferred.
Integration status: PR #21 merged; independent browser acceptance pending.

Requirement: interactively create/edit code, Mermaid, equation and Graphviz source blocks without rewriting neighbouring Markdown or executing displayed code. Use existing locally packaged engines.

Implementation: conservative top-level fenced-block adapter, byte-preserving unchanged source (including CRLF), stale target checks and fence length adjusted for literal closing markers; source editor with language selector, templates, explicit draft apply and discard. Per-block language/copy-source controls; existing local Highlight.js and Mermaid (strict, sanitized SVG), added locally bundled KaTeX display math for fenced math blocks, with no trust, bounded expansion/size/source and isolated macros. Failed render retains source; DOT source is editable and explicitly labelled as not rendered. Only simple top-level fences are available for structured editing; ambiguous HTML, front matter and unsupported attributes require source mode. KaTeX 0.16.47 is already locked as a Mermaid dependency; no package/lockfile change, no new CI image. DiagramBridge repository README lookup returned empty repository; Graphviz rendering awaits that integration or separate approved renderer, not arbitrary host subprocesses. Inline equation syntax, advanced AST/rich editor and Word/PDF parity remain future work.

Evidence:
- Files: frontend/src/blocks.ts, BlockEditor.tsx, main.tsx, style.css, workspace.test.ts, frontend/tests/browser-smoke.mjs, tests/test_v3_workspace.py.
- Local: 16 frontend tests passed, including fenced-source preservation, unsupported/fake insertion rejection, literal fence handling, KaTeX output and blocked trusted URL commands. 52 backend tests passed; 3 live PostgreSQL tests skipped. TypeScript/Vite build succeeded (existing chunk-size warning); UDA manifest verified 65 assets including KaTeX fonts. Browser smoke expanded and syntax checked; actual browser acceptance pending (local Chromium binary unavailable).
- [x] ForgeBridge exact-head CI passed at 93635760f13acff3a8a096b30d9c38895eb870c5; PR #21 merged at 019e9e1163ec859e7d1dbecefa1569c024cbbc02.
- [ ] Independent browser acceptance for source/preview modes, local font and script loading, code/Math/Mermaid/DOT source, save/reopen and v2 fallback.
- [ ] Later increment: Markdown capability registry and Knowledge reference; Graphviz graphical renderer and inline equations remain pending.

### DEV-016 — Notes 3 Phase 3C.1: packaged Knowledge Library and AI reference context
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase3c-knowledge
Depends on: DEV-015 merged; DEV-004/005 planned reference seed.
Integration status: PR #22 merged at f4e9d09e32ea3cd3cd9e2654f69144372045bf19; independent browser/model acceptance pending.

Requirement: authoritative built-in reference accessible without AI/internet, shared runtime capability registry and bounded cited AI reference context; explicitly distinguish current preview/authoring support from generic Markdown syntax and future export formats.

Implementation: fixed packaged cheat sheet (original committed seed unchanged), 17 stable sections plus generated capability article with 22 feature entries, source-derived version hash and registry version, lexical search and bounded relevant passages (up to four, 10,000 characters with exact server-generated citation metadata). GET list/search and exact article/section APIs under existing read permission; no filename lookups. Knowledge dialog searchable, preview/source, copy and explicit append to current draft; references carry exact version and reject stale source. Optional built-in reference checkbox for chat/skills and a knowledge-only chat scope that never retrieves notes/attachments and ignores supplied note IDs. Server returns references supplied to the model, not verified model citations; model instructed to treat retrieved text as data and honor runtime status. AI proposals still require existing approval, no mutation. Default legacy API behavior unchanged when reference flag absent. No database, package or container changes. Custom articles, user publishing, scoped membership and versioning, full export parity remain future work.

Evidence:
- Files: notes_app/knowledge.py, routes.py, acl.py, services.py; frontend/src/KnowledgeDialog.tsx, main.tsx, style.css, frontend/tests/browser-smoke.mjs; tests/test_knowledge.py. Existing docs/knowledge/markdown-cheat-sheet.md seed blob SHA unchanged (9770f91fe703500b48b59841e0c013915d491109).
- Local: 56 backend tests passed, 3 live PostgreSQL tests skipped; versioned registry, ranked lookup, exact citation sources, knowledge-only private-note exclusion, opt-out, missing source, proposal-no-mutation and owner gate. 16 frontend tests, TypeScript/Vite production build and 65-asset UDA manifest passed; extended browser smoke syntax checked, no browser binary available.
- [x] ForgeBridge exact-head CI passed at 7b22afb5479d61a2749d443538057fc60859ccd8; PR #22 merged at f4e9d09e32ea3cd3cd9e2654f69144372045bf19.
- [ ] Independent browser acceptance, real-model citations and rewrite review; no claim of model citation correctness.
- [ ] Later DEV-004/005: full fixture/export parity, custom curated knowledge and version management, dictionary/STE integration, eventual multiuser scope.

### DEV-017 — Notes 3 Phase 4A.1: offline formatted document export
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase4a-export
Depends on: DEV-016 merged.
Integration status: PR #23 merged at b4bf8eeb944daedb22fb6ea7256940fe4102daaf; independent output acceptance pending.

Requirement: useful saved-document HTML, editable Word and multi-page PDF downloads while preserving Markdown as the authoritative source. No dependency, schema, CI container, deployment or v2 route change.

Implementation: read-only scoped GET endpoints for .html/.docx/.pdf, existing Markdown/backup unchanged. Existing Markdown parser plus stricter export sanitizer and bounded tree; standalone static HTML with restrictive CSP, no remote image loads; real editable DOCX tables with header rows, alignment and inline emphasis; A4 Word and PDF with margins, headings, basic lists, code and pagination. Code remains text; Mermaid, Graphviz and equations are labelled source, images shown as alt-text placeholders; PDF/Word links are visible text, HTML absolute HTTP(S)/mailto links clickable. No external fetch, subprocess, AI or file access by document content. Formatted exports limited to 512 KiB source, 20k parsed elements, depth 32, Word tables to 20 columns/4000 cells and PDF to 200 pages. PDF explicitly rejects detected character loss rather than returning silently clipped output; this is a conservative guard, not visual parity proof. Browser Export links require saved documents. Capability registry updated to v1.1. No templates, rich table merge, rendered diagrams, equations, image embedding, actual Word visual acceptance or full Markdown fidelity yet.

Evidence:
- Files: notes_app/document_export.py, routes.py, acl.py, knowledge.py; frontend/src/main.tsx, TableEditor.tsx, BlockEditor.tsx, frontend/tests/browser-smoke.mjs; tests/test_document_export.py, test_knowledge.py, test_workspaces.py.
- Local: 62 backend tests passed, 3 optional live PostgreSQL skipped; actual DOCX reopened and editable table checked, PDF opened/text checked and pagination/clipping guard, HTML security, scoped route regression, source unchanged. 16 frontend tests, TypeScript/Vite build, 65 UDA assets verified. Isolated Chromium browser smoke passed (including built-in Knowledge, table/block editor, all three formatted export links and responses, long document, import, recursive sections, v2 fallback); explicit accessible labels and ambiguous search test selector corrected.
- [x] ForgeBridge exact-head CI passed at 6a0ea81a9c87b726ea5d557d0f0971d2993aafd1; PR #23 merged at b4bf8eeb944daedb22fb6ea7256940fe4102daaf.
- [ ] Independent output visual/fidelity, UDA deployment and Word application acceptance; rendered diagram/equation/image adapters and document templates follow.

### DEV-018 — Notes 3 Phase 4A.2: graphical exports and page profiles
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase4a2-graphics
Depends on: DEV-017 merged.
Integration status: PR #24 merged at 8287096e536a5f74395831657d879df7d9f4a6bf; independent production/Office fidelity acceptance pending.

Requirement: embed Mermaid and display-equation graphics and document images across HTML, Word and PDF, with selectable paper, orientation, margins, title header and page numbering. Retain saved Markdown and the v2 fallback; no new dependencies, database or CI container changes. DiagramBridge remains an independent project.

Implementation: explicit Formatted export dialog reads scoped saved-note manifest and exact revision token (note ID/title/source/update time); derives block positions from server export model. Existing bundled Mermaid in strict mode, no configuration directives; existing KaTeX parser in untrusted, bounded mode produces native MathML for browser rasterization. Browser renders to bounded PNGs and sends only base64 raster assets, never arbitrary markup or file paths. Failed technical render requires user confirmation to retain labelled source. Server validates known positions and exact saved revision, validates image type/dimensions before native decode, re-encodes PNG/JPEG, and embeds via data-only HTML, native Word pictures and in-memory PDF archive. Linked local PNG/JPEG attachments resolve only for the current scoped note from UUID-stored file; missing, external, other-document or unsupported images remain text placeholders. No network fetching or stored temporary graphics. First 16 eligible objects, 4 MiB per image, 2400px dimensions, 4MP, 12 MiB aggregate normalized graphics, 18 MiB request limit. A4/Letter, portrait/landscape, 15/20/25 mm margins; optional title header/page fields Word, title/page x of y PDF; HTML print CSS page settings (not running headers/page numbers). Quick export links continue source/description fallback. PDF checks detected text/graphic loss and out-of-page images. Markdown remains unchanged; picture insert action for linked attachments; versioned capability registry 1.2. Rendered pictures not editable diagrams or native Word equations. Graphviz, uploaded custom Word templates, rich layout, remote assets and complete fidelity remain deferred.

Evidence:
- Files: notes_app/document_export.py, export_graphics.py, routes.py, acl.py, knowledge.py; frontend/src/exportGraphics.ts, ExportDialog.tsx, main.tsx, frontend/tests/browser-smoke.mjs; tests/test_export_graphics.py, test_workspaces.py.
- Local: 65 backend tests passed, 3 optional live PostgreSQL skipped; valid/malformed rasters and dimensions, exact revisions, cross-note isolation, scoped route policy, HTML/Word/PDF embedded images, page dimensions and numbering. 16 frontend tests and TypeScript/Vite build; 65 UDA manifest assets verified. Isolated Chromium smoke passed actual HTML, DOCX and PDF enhanced downloads with two rendered technical blocks, source fallback for DOT, selected landscape and header/page options, plus existing Knowledge/navigation/technical editor and v2 regressions.
- [x] ForgeBridge exact-head CI passed at 6f82f3340f17dbe444568d9ef87a22efd2410976; PR #24 merged at 8287096e536a5f74395831657d879df7d9f4a6bf.
- [ ] Independent UDA production, actual Word application, more complex Mermaid and equation/browser compatibility, custom template and detailed cross-format fidelity.

### DEV-019 — Notes 3 Phase 5A: scoped custom dictionary and AI terminology
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase5a-dictionary
Depends on: DEV-018 merged; Phase 2B.3 multiuser activation remains deferred.
Integration status: PR #25 merged at 4e6153042cd5d18e8f83f83175bf3d5ffc919e24 after exact-head ForgeBridge success.

Requirement: editable technical vocabulary and abbreviations for library/workspace and individual documents; explicit review before AI use, import/export, data preservation and future STE validation. Do not redistribute or imply the official ASD-STE100 word list, and do not change the owner admission model.

Implementation: additive notes_dictionary_entry table with nullable legacy workspace, optional document FK, derived scope key, casefolded NFKC term key, kind, POS, meaning/expansion, up to 20 alternative forms, source, approval state, timestamps, optimistic version and uniqueness on scope/term/type/POS. Library and document scopes are separate; owner adoption assigns existing entries transactionally alongside notebooks. Scope before every lookup, backup, mutation and AI context; confirm delete and early stale/version rejection; document purge removes its entries, Trash blocks edits. Serialised writes recheck workspace identity under structure lock. SQLite additive create; PostgreSQL locked schema upgrade validates earlier schema before creating only known additive tables; offline migration checks scopes, normalized data, orphans and uniqueness. REST CRUD, bounded search/pagination, versioned JSON import (atomic, duplicates reject, imported as drafts, max 250 entries/2 MiB per batch; workspace max 5000), JSON export and backup metadata. Notes v3 Review → Custom dictionary dialog, both scopes, explicit approval; changes to fields reset approval checkbox. Optional AI opt-in supplies only matching approved entries from visible library/current document, capped at 20 entries/10,000 chars; document-specific approved meaning overrides matching library term/type/POS; built-in knowledge-only mode excludes private dictionaries. AI returns supplied term ID/version/scope and cannot mutate dictionary/docs. Custom terminology is not an STE certificate; no normative words, grammatical analysis or word-by-word checker yet. No new package/dependency or CI container changes.

Evidence:
- Files: notes_app/models.py, dictionary.py, postgres_schema.py, migrate_postgres.py, workspaces.py, routes.py, acl.py, services.py, knowledge.py; frontend/src/DictionaryDialog.tsx, main.tsx, style.css and frontend/tests/browser-smoke.mjs; tests/test_dictionary.py, test_postgresql_live.py.
- Local: 71 backend tests passed, 3 live PostgreSQL skipped. CRUD, scope/ownership adoption, version conflicts, pagination, explicit approval, atomic import, backup/dry-run migration, hidden-document protection, matching and model prompt isolation checked. 16 frontend tests, TypeScript/Vite build, 65 UDA assets verified; isolated Chromium browser smoke passed approved library and document draft entries, opt-in AI request and supplied version display with synthetic response, existing graphical export and v2 regressions.
- [x] ForgeBridge exact-head CI passed at e5ad2eac6283c46f481fa208487d22c2735ab2fd; PR #25 merged.
- [ ] Independent live PostgreSQL additive migration and actual UDA/browser acceptance, real model interpretation.
- [ ] Phase 6: authorised local STE dictionary issue/version import; deterministic word-by-word evidence, grammatical/meaning review, unknown vocabulary and separate custom term status. No certification claims. Organisation-wide sharing, custom knowledge authoring, dictionary revision history and AI-proposed terminology changes remain future work.

### DEV-020 — Notes 3 Phase 6A: authorised STE reference and word-by-word vocabulary review
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase6a-ste
Depends on: DEV-019 merged.
Integration status: PR #26 merged at 7978d2f7931479944b937b03b60341080815ac65 after exact-head ForgeBridge success.

Requirement: deterministic lexical evidence against user-authorized imported vocabulary, distinct from approved custom terminology. Use the findings in optional AI review without allowing silent edits, and retain v2 and existing storage.

Implementation: additive private notes_ste_reference table with scope, issue/source, canonical payload SHA-256, revision and timestamp; only owner-authorized explicit replacement, optimistic version check under existing workspace write lock. No standards content bundled. Validated structured JSON, up to 30,000 entries/5 MiB, explicit forms, multiple POS/senses, alternatives. Existing owner adoption, backup and offline migration validate/retain reference. Review → STE vocabulary check handles exact current Markdown body including unsaved draft; conservative Markdown syntax masking, literal casefolded NFKC word/phrase matching, UTF-16 source offsets, line/column, occurrence counts, filter/pagination and source selection. Imported allowed/not-allowed/conflicting senses, approved/draft custom terminology, missing/unlisted reference, and numbers/identifiers distinguished; no custom override of listed restrictions. No full grammatical or semantic verification; no certification or percent compliance. Opt-in current saved document AI lexical findings (bounded distinct occurrences and alternatives), reference receipt and normal proposal approval; no whole reference submission. No dependency or container change, no multiuser activation. JSON format documented; no PDF transcription/import, historical reference versions or complete Markdown parsing yet.

Evidence:
- Files: notes_app/ste.py, models.py, postgres_schema.py, migrate_postgres.py, workspaces.py, routes.py, acl.py, services.py, knowledge.py; frontend/src/SteDialog.tsx, main.tsx, style.css, frontend/tests/browser-smoke.mjs; tests/test_ste.py, test_postgresql_live.py; docs/ste-reference.md.
- Local: 75 backend passed, 3 optional live PostgreSQL skipped; import/validation/version, exact lexical classifications and UTF-16 positions, Markdown exclusions, owner adoption, backup and migration, scoped dictionary, nonmutation and AI opt-in. 16 frontend tests, TypeScript/Vite production build, 65 manifest assets verified. Isolated Chromium smoke passed synthetic reference import, report and exact source selection, plus earlier dictionary, graphical export, navigation and v2 behavior.
- [x] ForgeBridge exact-head CI passed at eef34c9631fb0fa99e70bc5989fdfde212bd813b; PR #26 merged.
- [ ] Independent authorized real reference import, technical author review, live PostgreSQL and UDA acceptance; Phase 6B grammar/writing rules/contextual meaning and proposed correction review.

### DEV-021 — Notes 3 Phase 6B: writing-rule review and approval-bound STE rewrite
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase6b-ste-review
Depends on: DEV-020 merged.
Integration status: PR #27 merged at 405f122d18958c9cf8eb3cd7e2438e6c71eeb3ea after ForgeBridge exact-head success.

Requirement: distinguish deterministic measurable review aids from unresolved language judgments, add procedural/descriptive writing profiles, and give the AI assistant a review-first rewrite operation without changing storage, dependencies, owner security, v2 fallback or deployment.

Implementation: optional profile on existing scoped STE check API; legacy lexical-only callers unchanged. Approximate sentence/paragraph metrics using public Issue 9 numerical targets (5.1, 6.3, 6.6); conservative Markdown syntax masking, headings/table separation, independent simple list items, common abbreviation and decimal boundary handling. Possible passive voice, procedural first-word nonverb and second-action candidates based on imported POS, multiple sense/meaning evidence; all labelled review aids, not grammatical classification or certification. Exact UTF-16 locations, excerpts, counted findings and explicit 1,000-result cap. No full standard or dictionary bundled. Review dialog selects profile and toggles vocabulary/writing findings with source navigation. Dedicated AI skill requires explicit consent, current saved revision, nonempty body ≤18,000 chars (no silently truncated body); bounded matched lexical evidence and writing findings, no other notes or attachments. Before/after checks use one reference/custom snapshot, warn about numeric/excluded-Markdown changes, absence of reference and substantial word loss. Proposal displays original and revised body and findings; separate acknowledgement before apply, then save to commit revision. No model writes or automatic changes. No schema, dependency, CI container or deployment change.

Evidence:
- Files: notes_app/ste_rules.py, ste.py, routes.py, services.py, knowledge.py; frontend/src/SteDialog.tsx, main.tsx, workspace.ts, style.css, frontend/tests/browser-smoke.mjs; tests/test_ste_rules.py; docs/ste-reference.md.
- Local: 81 backend passed, 3 optional live PostgreSQL skipped; profile limits, source positions, syntax exclusions, sense and language candidates, legacy endpoint, invalid profiles, scope, stale/consent checks, model input isolation and nonmutation, numeric and protected syntax warnings, long-input refusal. 16 frontend tests, TypeScript/Vite production build, 65 UDA assets verified. Isolated Chromium smoke passed writing and lexical review, synthetic AI proposal, consent, disabled apply until acknowledgement, draft application and existing v2/export/navigation regression.
- [x] ForgeBridge exact-head CI passed at 37258aad61ffbf473c9c848c7d3bc0785d82680d; PR #27 merged.
- [ ] Independent real-model, authorized reference and technical-author acceptance. Full normative word-count, writing-rule coverage, contextual POS/semantic judgment and mixed-profile block review remain future work.

### DEV-022 — Notes 3 Phase 7A: approval-bound multi-document AI operation plans
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase7a-ai-operations
Depends on: DEV-021 merged.
Integration status: PR #28 merged at 299c97fe5400f367b5535d2986447c5d7bfbc4c5 after ForgeBridge exact-head success.

Requirement: give the assistant a real multi-document creation/rewrite/rename/move workflow while preserving the user's sole authority over applying changes. Retain scoped ownership, revision recovery, atomicity and Notes v2 fallback. Do not enable arbitrary model database/file access or multiuser admission.

Implementation: private additive notes_ai_operation_plan table with random ID, scope, canonical payload digest, pending/applied/discarded/expired state, expiration, result receipt and timestamps. Explicit consent before sending selected source body/location data and instruction (no other docs or attachments). Strict JSON allowlist (create/update, unique selected source IDs, optional title/body and move only to preselected existing destination); up to 8 sources, 12 operations, 24k chars/body, 80k total, 4k instruction. No silently truncated inputs. Reads validated under structure lock; release before AI call, reacquire to verify source snapshots and ancestor path after generation. Plan expires after 20 minutes, 20 pending max; review exact server-stored proposals, digest confirmed on apply, entire batch revalidated/committed under same lock, retry returns same applied receipt. Force recovery revision for every updated document; keep IDs, tags, attachments and metadata; newly created docs independent/no attachment copying. Terminal payload scrub, expired bodies hidden and cleared on discard/next successful generation. Audit receipts available through scoped history and ZIP backup; additive SQLite/PG and offline migration validation, adoption invalidates pending legacy plans. UI Review → AI document operations supports source selection/filter, existing destination, preview original/proposed Markdown, explicit approve/discard, reopen history and refresh changed active note. Owner-only endpoints in UDA mode; legacy trusted mode unchanged. No container/dependency/deployment changes. Section moves/renames, source merging/splitting/archive, whole-batch undo, attachment and dictionary operations remain separate increments.

Evidence:
- Files: notes_app/ai_operations.py, models.py, routes.py, acl.py, services.py, postgres_schema.py, migrate_postgres.py, workspaces.py; frontend/src/AiOperationsDialog.tsx, main.tsx, style.css, frontend/tests/browser-smoke.mjs; scripts/test-v3-browser.sh; tests/test_ai_operations.py, test_postgresql_live.py; docs/ai-document-operations.md.
- Local: 87 backend passed, 3 live PG skipped; consent, allowlist, unselected/hidden scope, stale source/destination, concurrent edit during model call, rollback on database failure, recovery revision, attachment retention, retry idempotency, expiry, discard, additive upgrade, migration and backup audit. 16 frontend tests, TypeScript/Vite production build, 65 UDA assets verified. Isolated Chromium acceptance passed actual plan creation and atomic batch application against fixture DB using synthetic model response, blocked apply before acknowledgement, no pre-approval note creation, earlier STE/Markdown/export/v2 regressions.
- [x] ForgeBridge exact-head CI passed at 2a716c2447b25a25268bf9b9ef03d04d9057ef5b; PR #28 merged.
- [ ] Independent actual configured model, live PostgreSQL, production deployment and user acceptance. Phase 7B: recursive section operation plans and richer recovery, followed by Script Studio.

### DEV-023 — Notes 3 Phase 7B: advanced library restructuring and recovery
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase7b-restructure
Depends on: DEV-022 merged.
Integration status: PR #29 merged at a96b6a917ce4c8f5380b37517f74795fa92dbbae after ForgeBridge exact-head success.

Requirement: expand AI operation plans to recursive sections, document merging/splitting, larger batches and safer recovery while maintaining the explicit plan approval boundary.

Implementation: extend the existing plan JSON protocol (no new tables or dependencies): 12 individually selected saved docs, 20 operations, 120k combined body characters, 24k per body; up to 8 disjoint section roots, 250 sections, 1,000 descendant documents, 350k serialized section metadata characters. Explicit consent discloses section metadata including archive/Trash, never sends descendant bodies or attachments. Snapshot full selected tree and ancestor location, reject overlapping selections or destinations inside selected trees. Create sections under chosen existing parent; rename/move selected roots using existing deterministic section movement logic; preserve descendants, IDs, archive/Trash states and attachments, force recovery revisions for affected notes on moves. Merge and split create new outputs and keep original selected source documents unchanged; no attachment copying, silent rewrites or source archival. Review lists all affected descendant IDs/titles/status; atomic transaction and idempotent approval. Receipts record previous section details and path and move recovery revisions. Document-only batches can be explicitly undone as one transaction using post-apply note/location fingerprints including tags and attachment metadata; restore former revision and path or move new outputs to Trash, with further forced revision and idempotent receipt. Undo fails closed on later edits, missing revision or changed location. Prior 7A plans remain valid; earlier receipts and section/mixed batches require manual undo. No schema, dependency, container, multiuser or deployment change.

Evidence:
- Files: notes_app/ai_operations.py, routes.py, acl.py; frontend/src/AiOperationsDialog.tsx, frontend/tests/browser-smoke.mjs; scripts/test-v3-browser.sh; tests/test_ai_operations.py; docs/ai-document-operations.md, README.md, TODO.md.
- Local: 91 backend passed, 3 optional live PostgreSQL skipped; recursive cross-notebook move, archive/Trash retention, descendant metadata-only prompt, cycle/overlap rejection, stale ancestor, merge/split source protection, undo/replay and atomic conflict refusal. 16 frontend tests, TypeScript/Vite build, 65 UDA assets verified; isolated Chromium smoke passed real plan apply, explicit undo, section creation and existing v2/export/STE regressions against a fixture DB with synthetic model.
- [x] ForgeBridge exact-head CI passed at 258507fa56c5dd7cf3b4717d545a991881571cef; PR #29 merged.
- [ ] Independent actual configured model, live PostgreSQL, UDA and user acceptance. Automatic section/mixed batch undo and attachment/archival operations remain future work; next increment isolated Python Script Studio.

### DEV-024 — Notes 3 Phase 8A: Python Script Studio and bounded document SDK
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase8a-script-studio
Depends on: DEV-023 merged.
Integration status: PR #30 merged at 621ccf98fc25c831ac74450a9c2b90184952ec9d after ForgeBridge exact-head success.

Requirement: enable owner-authored scripts to create, modify and move documents, with exact preview and user approval, without permitting arbitrary code in the Flask process or requiring the deferred container upgrade. Offer optional AI script authoring, not automatic execution.

Implementation: owner-only local preview API interprets a closed Python AST subset using inert selected-note id/title/body values. No eval/exec/compile, arbitrary attribute dispatch, files, imports, networking, external packages or DB objects. Allowlisted assignments, for/if, comparisons, string methods, simple f-strings, bounded indexing/slices, create/update SDK. 12k script chars, 1,000 AST nodes, 4,000 steps, 4M text work units, 64 variables, 512 list items, 48k intermediate text chars; existing 12 sources / 20 operations / 24k per body / 120k combined plan limits. Preview releases initial snapshot transaction before interpreting and uses the existing locked immutable plan persistence path, source/destination revalidation, explicit digest approval, revision recovery, idempotent apply and conditional undo. Plan and receipt retain runtime and UTF-8 script SHA-256, not source script; backup/migration retain audit. Optional separate AI draft endpoint sends only explicit instructions and static SDK description, returns editable source; never executes or applies it. Script Studio reuses plan dialog and history, code editor, .py local import/export, example, SDK help, AI draft and separate local preview confirmation. No new tables, dependencies, container changes, production deployment or multiuser activation. General-purpose Python requires a separate approved isolated runner (Phase 8B), not the restricted interpreter.

Evidence:
- Files: notes_app/script_studio.py, ai_operations.py, routes.py, acl.py; frontend/src/AiOperationsDialog.tsx, main.tsx, style.css, frontend/tests/browser-smoke.mjs; tests/test_script_studio.py; docs/script-studio.md, NOTES_V3_DESIGN.md; README.md, TODO.md.
- Local: 110 backend tests passed, 3 optional live PostgreSQL skipped, including 19 Script Studio tests for syntax/operation allowlists, resource limits, no unselected sources, AI-free execution, owner and consent gates, stale plans, exact digest, attachment/revision preservation, idempotency, undo, backup and migration provenance, AI draft input isolation. 16 frontend tests, TypeScript/Vite build and 65 UDA assets verified. Isolated Chromium smoke passed script preview against fixture database, no writes before approval, actual apply and undo; prior AI plan, STE, export, and v2 regressions. Initial system Chromium lacked its executable; existing test-only Chromium binary restored from local package and smoke rerun successfully.
- [x] ForgeBridge exact-head CI passed at f6a082774c1cad8421953f77cf57e17c3cabf593; PR #30 merged.
- [ ] Independent actual configured AI model, production/UDA browser and live PostgreSQL acceptance. Phase 8B: general-purpose Python container runner, staged files, expanded SDK, persistent script catalogue/versioning. Requires separate runner configuration/acceptance; no arbitrary Python in web process.

### DEV-025 — Notes 3 Phase 8B: optional isolated general-purpose Python preview
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase8b-isolated-python
Depends on: DEV-024 merged.
Integration status: local host protocol and UI validated; ForgeBridge passed and PR #31 merged; actual Podman execution pending.

Requirement: isolated general Python and installed image imports without arbitrary execution in Flask, host data access, default networking or changing the existing CI container. Reuse approval/recovery boundary.

Implementation: explicit disabled-by-default service settings; authenticated provisioned UDA owner only, immutable local image ID, no automatic pulls/builds/installs, Linux non-root local Podman and strict preflight rootless/seccomp/cgroup v2 delegation. Fixed command, minimal environment/config, empty hooks and privately owned empty rootless mounts.conf; nomap user namespace, UID/GID 65534, private namespaces, no capabilities/network/healthchecks/image volumes, no host data mounts, read-only root and 16 MiB scratch. Bootstrap checks identity, privileges, seccomp, mounts, scratch, interface and quotas before executing source in the container. Limits 256 MiB RAM/no swap, 0.5 CPU, 32 pids, 64 fds, 20 sec container / 25 sec host run, 1 MiB combined output. Per-instance flock, force cleanup and blocked marker on cleanup failure. Bounded independent preflight/setup/cleanup time, stderr discarded, sanitized error line. Only selected ID/title/body values and source staged via stdin; all output validated as untrusted create/update/merge/split plan, digest bound to image/script SHA-256 and original snapshot, explicit separate approval, no re-execution, revisions/undo. UI selector disabled until configured, bounded mode unchanged, optional AI drafting remains bounded. No schema, new dependencies, container or deployment changes; generated files discarded and no script catalogue yet.

Evidence:
- Files: notes_app/isolated_runner.py, isolated_payload.py, __init__.py, routes.py, acl.py; frontend/src/AiOperationsDialog.tsx, frontend/tests/browser-smoke.mjs; tests/test_isolated_runner.py; scripts/test-isolated-runner.py; docs/isolated-python.md, script-studio.md, README.md, TODO.md, .env.example.
- Local: 126 backend passed, 3 optional live PostgreSQL skipped; 16 new host-protocol tests (configuration/owner gates, exact command, preflight failures, bounded subprocess I/O/timeout, trusted synthetic payload SDK, simulated container response apply/undo/stale, untrusted output, staging/cleanup/block marker). 16 frontend passed, TypeScript/Vite build, 65 UDA assets verified; isolated Chromium smoke passes default disabled isolated option and existing bounded preview/apply/undo, STE/export/v2 regressions.
- Actual Podman unavailable in local executor. Host acceptance script provided for independently testing real approved rootless image on intended service account. Do not enable until passed and user approves production configuration; strict mount/limit checks may reject unsupported installations.
- [x] ForgeBridge exact-head CI passed at a240620e3d34f62f5cbe0ef204a4b060413a7798; PR #31 merged at 220ec6a03dfacabb07d450a5e3dede23ee84255c.
- [ ] Real rootless Podman, production/UDA and optional live PostgreSQL acceptance. Next: persistent script catalogue/versioning (8C), generated file/attachment SDK (8D).

### DEV-026 — Notes 3 Phase 8C: reusable script catalogue and AI recommendations
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase8c-script-library
Depends on: DEV-025 merged.
Integration status: local regression and browser acceptance passed; ForgeBridge passed and PR #32 merged; independent deployed acceptance pending.

Implementation: owner-scoped persistent scripts with immutable append-only versions, category/description filtering, archive/restore, runtime and source digest, optimistic version checks, 60 scripts/30 versions per script. Save does not execute. Metadata-only, explicit opt-in AI recommendations with strict ID and current-version validation; no source or document content sent. Explicit load and preview consent, exact source/runtime provenance in immutable approval plan, existing apply and undo controls. Two additive SQLite/PostgreSQL tables, bootstrap adoption, backup and migration validation. No dependencies/container changes, multiuser activation or v2 changes. File and attachment promotion is a separate 8D increment because it needs dedicated staging, validation, rollback and real isolated-runner acceptance.

Evidence:
- Files: notes_app/script_library.py, models.py, routes.py, acl.py, services.py, workspaces.py, postgres_schema.py, migrate_postgres.py, script_studio.py, isolated_runner.py; frontend/src/ScriptLibrary.tsx, AiOperationsDialog.tsx, frontend/tests/browser-smoke.mjs; tests/test_script_library.py, test_postgresql_live.py; docs/script-library.md, script-studio.md, isolated-python.md; README.md and TODO.md.
- Local: 131 backend passed, 3 optional live PostgreSQL skipped; five new catalogue tests for history, exact source provenance, approval, AI opt-in, invalid inputs, owner adoption/CSRF and additive SQLite upgrade. 16 frontend passed, production TypeScript/Vite build, manifest and 65 assets verified. Chromium fixture smoke passed saved v1/v2, historical load, exact provenance, no writes before approval, apply/undo, earlier v2 and v3 regressions. Existing large-bundle and Python deprecation warnings remain.
- [x] ForgeBridge exact-head CI passed at 2f5ece27f380e2a823d3dfec7deac807e5547a20; PR #32 merged at baac226138101e9af028bb5782385ebbde85837e.
- [ ] Independent real configured AI, Podman, PostgreSQL and deployed/UDA acceptance.

### DEV-027 — Notes 3 Phase 8D: generated file attachments
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase8d-generated-files
Depends on: DEV-026 merged.
Integration status: local API and simulated isolated runner tests and browser workflow passed. ForgeBridge passed and PR #33 merged; real runtime/deployment acceptance pending.

Implementation: isolated SDK attach(note_id, filename, text_or_bytes). Host validates selected document, exact allowed fields, safe ASCII name, extension, strict base64, UTF-8 text, count, size and SHA-256. File-only plan, four files maximum, 128 KiB/file and 256 KiB total. Binary files are opaque downloads; no host parser. Pending bytes are held in the existing immutable plan, not uploaded. Browser shows destination/name/size/hash, text and exact download. Separate digest approval rechecks snapshots, writes new exclusive private files, syncs bytes and directory, commits attachment records and audit receipt together. Existing files are not overwritten. Preparation failure rolls back and removes new files where possible; uncertain commit retains files, retry verifies exact bytes and returns previous receipt if committed. A crash may leave a private unreferenced file. Manual recovery via existing v2 attachment removal, not automatic undo. No new database tables, dependencies, configuration, container changes or multiuser activation. No combined document/file mutations; create a document first. The existing isolated runner remains disabled until independent acceptance.

Evidence:
- Files: notes_app/generated_files.py, isolated_payload.py, isolated_runner.py, ai_operations.py, routes.py; frontend/src/AiOperationsDialog.tsx, style.css, frontend/tests/browser-smoke.mjs; tests/test_generated_files.py; scripts/test-isolated-runner.py; docs/generated-files.md, isolated-python.md, script-studio.md, script-library.md; README.md, TODO.md.
- Local: 149 backend passed, 3 optional live PostgreSQL skipped; 18 new generated-file tests (strict limits, target scope, non-isolated origin rejection, exact preview, separate approval, idempotency, no overwrite, stale/discard, backup/migration, rollback, uncertain commit retry, symlink refusal and fixed bootstrap SDK fixture). 16 frontend passed, TypeScript/Vite production build, manifest and 65 assets verified. Chromium smoke passed generated file text review and byte-exact download, disabled apply before approval, simulated isolated runner and apply receipt, prior real bounded script and v2/v3 regressions. Initial browser selector ambiguity corrected and rerun. Existing Vite large-chunk and Python deprecation warnings remain.
- [x] ForgeBridge exact-head CI passed at 23518348f6830610ee04bf1d80fd94d79094d920; PR #33 merged at 91197c5ed0c841989c9d7734cc8ed71f121c3906.
- [ ] Independent real rootless Podman, live PostgreSQL and deployed/UDA acceptance. Host acceptance script now tests generated file bytes; no actual Podman installed in local executor.
- [ ] Future: larger outputs, native binary validation/extraction, combined document/file operations and automatic attachment recovery.

### DEV-028 — Notes 3 Phase 8E: generated attachment undo and recovery
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase8e-file-recovery
Depends on: DEV-027 merged.
Integration status: local API regression and simulated browser workflow passed; ForgeBridge and independent deployment acceptance pending.

Implementation: explicit digest-approved undo for generated-file-only receipts, including Phase 8D receipts. Verify every scoped attachment ID, document ID, generated stored path, original name, MIME, size, private regular file identity and SHA-256 before mutation. Detach all exact attachment records and mark undo/cleanup pending together in one SQL transaction; do not alter document titles, text, locations, revisions, or other attachments. Physical removal occurs only after confirmed commit, under a new lock and after checking no attachment record references the path. Revalidate bytes/file identity, sync directory removals, persist cleanup flags. A changed file or cleanup failure remains pending for explicit retry or administrator review. No unlink during uncertain commit; repeated undo is idempotent. Receipt-specific owner-only download verifies file identity and prevents stale links from returning unrelated files if SQLite reuses an attachment ID. UI displays file-only undo, detached names, and cleanup warning with separate retry approval. No schema, dependency, container, deployment, or multiuser changes. No file restore/redo or mixed document/file plans; real isolated runtime remains disabled.

Evidence:
- Files: notes_app/generated_files.py, ai_operations.py, routes.py, acl.py; frontend/src/AiOperationsDialog.tsx, frontend/tests/browser-smoke.mjs; tests/test_generated_files.py; docs/generated-files.md, ai-document-operations.md; README.md, TODO.md.
- Local: 158 backend passed, 3 optional live PostgreSQL skipped; 9 new test cases plus updated prior file workflow cover stale/missing/symlink and changed metadata refusal, attachment ID reuse, receipt download, preservation of later edits and attachments, partial cleanup and changed orphan refusal, failed and ambiguous commit, directory sync failure and safe retry. 16 frontend tests passed, TypeScript/Vite production build and 65 UDA assets verified. Chromium smoke passed file review/download, simulated isolated approval, explicit undo and cleanup retry, real bounded script and prior v2/v3 regressions. Existing large-bundle and deprecation warnings remain.
- [x] ForgeBridge exact-head CI passed at 2aa106b1c9b73d0423674ef6ef54fb641c2b3a9a; PR #34 merged at cf64322b4a093dadff1022ca3b3638bbbc54df75.
- [ ] Independent real Podman, live PostgreSQL and deployed/UDA acceptance.
- [ ] Future: larger output, combined document/file plans, file restore/redo and native binary validation/extraction.


### DEV-029 — Notes 3: AI document comparison workspace
Status: 🟡 IN PROGRESS
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev029a-comparison
Depends on: Existing v3 editor, preview, AI proposals and revision controls.
Can run in parallel with: Unrelated backend work; coordinate changes to the workspace and AI interface.
Integration status: DEV-029A foundation implemented; remaining increments pending.

Requirements:
- Add Compare as a third document view alongside Editor and Preview.
- When the user asks the AI to rewrite or modify a document, open Compare automatically. Show the original on the left and the AI draft on the right. Show progress in the draft panel as the AI generates text, where the model interface supports streaming.
- Keep the original read-only. Let the user edit the draft. Give each panel independent Markdown source and rendered preview controls. Support simultaneous previews, including Mermaid, tables and other supported Markdown.
- Add a sync-scroll control. Align corresponding headings and paragraphs where possible, with proportional scrolling as a fallback. Prevent scroll feedback loops. Let the user resize the panels and use a full-screen comparison.
- Add optional change highlighting for additions, deletions and modifications. Permit acceptance of individual changes or sections.
- Keep instructions, questions and explanations in the AI sidebar. Do not put the full rewritten document in the sidebar. Apply subsequent rewrite instructions to the current draft.
- Retain the draft when the user changes views. Provide draft recovery after interruption or reload. Bind each draft to the source document ID and revision. Prevent application to a different or stale document.
- Provide Apply changes, Save as new and Discard controls. Require explicit approval before changing the original. Create a recovery revision before applying changes. Preserve attachments and metadata.
- Make Compare available independently of the AI assistant. Plan later support for comparison of historical revisions and different documents.
- Use existing STE guidance when the user requests it. Reuse the existing editor, renderer, proposal and revision controls. Preserve v2 access and existing data. Do not change the database engine, CI container or deployment configuration for this feature without separate approval.

Acceptance:
- [ ] Rewrite opens Compare and displays the draft in the document workspace, not the chat sidebar.
- [ ] Both panels render Markdown and Mermaid correctly; independent source/preview controls, resizing and full-screen mode work.
- [ ] Sync scroll works in both directions with different document lengths, inserted sections and diagrams; independent scrolling works when disabled.
- [ ] Manual draft edits, repeated AI instructions, view changes and interrupted generation preserve the correct draft.
- [ ] Change highlighting and partial acceptance preserve unselected content.
- [ ] Apply, Save as new and Discard require the correct user action; stale revisions and cross-document application are blocked; recovery revision is verified.
- [ ] Existing editor, preview, AI, STE, export and v2 workflows pass regression tests.
- [ ] ForgeBridge CI, independent browser acceptance at root and UDA subpath, and user acceptance are recorded.

Evidence: DEV-029A implements manual and AI comparison mode; independent source/preview controls, original read-only, editable non-STE draft, proportional bidirectional scrolling, resizing and full-screen, explicit rewrite/refinement and view retention. Existing apply-to-draft then revision-guarded save retained. Revision-bound draft refinement uses existing model and reference options. STE draft stays read-only until reviewed. No browser storage of content. No dependencies, schema, container, deployment or access changes.
- Local: 169 backend passed, 3 optional live PostgreSQL skipped; 16 frontend passed, TypeScript/Vite build and 65 UDA assets verified. Browser fixture passed STE evidence gate, explicit rewrite, manual edit, refinement, view switching, full-screen, dual Mermaid render, bidirectional sync and existing v2/v3 regressions. First browser run identified test state leakage, corrected and rerun. The model response was simulated. Real model and UDA subpath acceptance pending.
- [x] DEV-029A ForgeBridge exact-head CI passed at 094a951acc729daf4b03ed250b73b73e6d3b9e74; PR #36 merged at d96a92f5cdb5d94be3686b6194f04e358c3c2e5a.
- DEV-029B: opt-in tab-local reload recovery and confirmed Save as new. Keep checkpoint identity, source ID/revision, expiry and proposal only; no default storage, no STE evidence or original snapshot persisted. Reconstruct base from current authorized note, reject mismatch or expired checkpoint. Recovery is not durable server backup; no guarantee across closed tabs and no encryption. Save as new sends exact source revision and confirmation to scoped endpoint, copies location, tags, source URL and proposed Markdown; attachments stay with original and links remain references. No schema, dependency, container, deployment or multiuser changes.
- DEV-029B local: 171 backend passed, 3 optional live PostgreSQL skipped; 17 frontend tests, TypeScript/Vite build, 65 manifest assets verified. Browser fixture passed opt-in storage, same-tab reload, preserved original, separate copied note and cleared checkpoint, plus existing workflows. Owner scope/CSRF/stale tests passed. Initial API test caught missing route parameter, corrected and rerun. Existing warnings remain.
- [x] DEV-029B ForgeBridge exact-head CI passed at 9569087993d0f1e5c56c8e38fcaeb350c473561c; PR #37 merged at ba4ab1c2f60ab6b6efe2a2dca62b3e9ff5d685bb. Independent live/UDA acceptance remains pending.
- DEV-029C: deterministic bounded line-level comparison, separate colored addition/deletion/modification review, select or reject change groups, reconstruct exact Markdown with unselected original content and unchanged line endings. Selection updates the proposal only; Apply to draft and Save remain separate approvals. STE evidence stays read-only during selection. Large ranges are grouped rather than incurring unbounded comparison cost. Matching unique ordered headings align in dual rendered preview with proportional interpolation/fallback and existing feedback prevention; source and mixed modes use relative scroll. No schema, dependency, container or deployment changes.
- DEV-029C local: 171 backend passed, 3 optional live PostgreSQL skipped; 20 frontend tests passed, 2,000 synthetic diff round trips, TypeScript/Vite build and 65 manifest assets verified. Browser fixture passed selective rejection preserving original content, approved save as new, STE selection refusal, actual bidirectional heading alignment after inserted content, and all previous workflows. Initial alignment test was too strict for asynchronous rendered layout (about 8px offset); adjusted to within one line and reran successfully. Existing warnings remain.
- [x] DEV-029C ForgeBridge exact-head CI passed at fe6593766651d1632b89643b2ceb4d166c9f01b6; PR #38 merged at 1c7f38f8e298025d86b2b5ffa984fc9d59fbbb72. Independent live/UDA acceptance remains pending.
- DEV-029D: stream normal rewrites/refinements into Compare using scoped revision-bound NDJSON; keep the original read-only and reveal live received-character count. Stop closes the browser reader and retains received text as an incomplete draft. Review and explicitly accept a partial draft before Apply or Save as new; optional tab-local recovery preserves its incomplete marker. Empty/failed start restores the previous valid proposal. Complete results retain the same prompt/reference options, normalization and ordinary approval flow. STE rewrite remains non-streaming to preserve exact evidence. No schema, dependency, container or deployment changes.
- DEV-029D local: 4 Python protocol tests and 4 frontend protocol/recovery tests passed; Python compile checks and browser fixture syntax checks passed. Execution environment reset: Flask/SQLAlchemy, frontend dependencies and browser binary unavailable; full API regression, TypeScript/Vite build, asset verification and browser acceptance were not run locally. Added isolated API and synthetic browser stop regression tests for CI/acceptance. Await ForgeBridge exact-head CI and independent live model/UDA acceptance. Upstream cancellation is best-effort because proxies and model servers may buffer responses.
- [x] DEV-029D ForgeBridge exact-head CI passed at 6e8b092e88da3d898588f7f894ba8a551d37b4f3; PR #39 merged at d3ce15d6401e2fe107ebd15d8a3c23dd6b5135bd. Independent live model/UDA acceptance remains pending.
- DEV-029E: Document history from the editor ribbon. Two scoped read-only endpoints return the latest 100 snapshot metadata rows and only the selected historical body; require exact current source revision, same note and non-Trash status, no-store response, and 200,000-character comparison bound without truncation. Current saved body remains the original; historical Markdown becomes an editable draft with the revision ID visible. Preserve current title, tags, location and attachments, use existing selective changes, Apply, Save as new and normal revision-guarded Save with forced recovery snapshot. Replacement of an existing proposal requires confirmation; cancellation leaves it intact. Opt-in tab recovery retains the historical revision ID, not old metadata. No AI, schema, dependency, container or deployment changes; v2 history/restore unchanged.
- DEV-029E local: 4 new frontend history tests and 4 existing streaming tests passed. Python compilation and browser fixture syntax passed. Added two Flask regression tests for metadata-only history, guarded detail, cross-note refusal, limits, preserved metadata and recovery snapshot, and a real browser fixture for historical draft selection and partial recovery. Local dependencies remain unavailable after workspace reset; full API regression, TypeScript/Vite build, manifest and browser execution not run locally. Await exact-head ForgeBridge and independent live/UDA acceptance.
- [x] DEV-029E ForgeBridge exact-head CI passed at 733e9f4c33bb6f6ee7e243516eb454a688a7f170; PR #40 merged at cb9150354d56633345eb462a86322a1c1c0512e6. Independent UDA acceptance pending.
- DEV-029F: explicit per-document server recovery dialog for verified UDA owner only. Save/replace, recover, and delete a private 200,000-character Markdown checkpoint. Isolated database namespace plus owner/workspace identity, source note ID, creation timestamp and exact revision. Atomic owner-only runtime files under instance/comparison-drafts; no schema or database-engine changes. Token compare-and-swap and existing structural write lock prevent concurrent silent overwrite. Partial/incomplete and historical provenance retained; dedicated STE evidence excluded. No AI request, automatic save or mutation of notes. Recover only for unchanged non-Trash source; stale/expired copies return metadata only and may be deleted/replaced. Recovery eligibility 30 days; no background cleanup, records persist until deletion/replacement/purge. Permanent note purge removes its private recovery before note deletion. Explicit save required before closing browser; normal Apply/Save and local Discard do not delete server copy. Not part of portable ZIP export; full instance backup includes files, but database namespace changes or workspace adoption prevent automatic recovery. No new dependencies, CI container or deployment changes.
- DEV-029F local: 4 isolated Python storage tests and 11 frontend tests (3 new, 8 prior history/streaming) passed; Python compilation and browser fixture syntax passed. Added UDA API regression for authentication, restart, CAS, stale refusal, delete and purge, and mocked server recovery browser-close/reopen fixture. Full Flask/SQLAlchemy, TypeScript/Vite, manifest validation and actual browser execution unavailable in local reset environment. Await exact-head ForgeBridge and independent owner/UDA acceptance.
- [x] DEV-029F ForgeBridge exact-head CI passed at 9a8e2081a172c477cbd8371003806bc076839e6d; PR #41 merged at 0736283f3de639b941ff16c6119dae0c846c6066. Independent owner/UDA acceptance pending.
- DEV-029G: Compare documents from the editor ribbon. Scoped title-search metadata pages (50 items; cursor pagination), include Archive but exclude current note and Trash; disambiguate titles with note ID and notebook/section. Load one chosen source snapshot via read-only endpoint with exact destination and source version guards, same scope, distinct IDs, no-store response, 200,000-character limit on both bodies, no truncation. The current saved document is the destination; donor body is copied into an editable proposal with donor ID/title shown. Reuse previews, heading sync, line-level selective acceptance, approved Apply to draft and normal guarded Save/forced snapshot or Save as new. Donor and destination metadata/attachments remain untouched, donor attachment links are references, not copied files. The donor is a snapshot, not a live link; later donor edits do not alter the draft. A recovered comparison retains destination-bound draft text but not donor metadata. No AI call, schema, dependency, container or deployment changes.
- DEV-029G local: 5 new frontend comparison tests and 11 prior streaming/history/server-recovery tests passed; Python compilation and browser fixture syntax passed. Added two Flask regression tests (archive, literal title search, pagination, stale source/destination, Trash, size and approved transfer preserving donor) and a browser fixture for selective cross-document transfer. Full Flask, TypeScript/Vite build, asset and actual browser checks unavailable in local reset environment; await exact-head ForgeBridge CI and independent UDA acceptance.
- [x] DEV-029G ForgeBridge exact-head CI passed at cbb76de59bb925ec6e5c871700581bedc179b18e; PR #42 merged at ca36248358e31c4105e9acb1426e38505746d0c8.
- DEV-029H: independent combined-workflow acceptance runner on loopback, using the real Flask owner/CSRF gate, mounted path, SQLite, private recovery files and actual chunked HTTP NDJSON transport from a deterministic synthetic Ollama provider. Includes complete and stopped rewrites, explicit recovery after closing a page, stale refusal, history, selective cross-document transfer, saved revision and v2 fallback. Shared AI content normalization removes only explicit Markdown wrappers, preserving Mermaid, Python and unlabelled code fences. No schema, dependencies, container or deployment changes.
- DEV-029H local: 11 pure Python tests (including actual loopback chunked provider and proxy checks), 16 comparison frontend unit tests, Python compilation and shell/browser runner syntax passed. Full Flask/browser run, TypeScript/Vite build and ForgeBridge exact-head CI pending; dependency installation is unavailable in this reset environment. See [comparison acceptance](docs/NOTES_COMPARISON_ACCEPTANCE.md) for the independent test procedure. Keep parent DEV-029 acceptance open until real model and UDA tests are recorded.
- [x] DEV-029H ForgeBridge exact-head CI passed at d9400b16ce7163648040ef754245b22d86b6dd3f; PR #43 merged at 87dac35c0a44ad0bcf48c8cfb803c0127ec8db5e. Independent full-browser, live-model and UDA acceptance remains pending.


### DEV-030 — Notes 3 Phase 8F: combined document and generated-file plans
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-phase8f-combined-plans
Depends on: DEV-028 merged.
Integration status: local API and simulated browser acceptance passed; ForgeBridge and independent acceptance pending.

Implementation: isolated SDK create/merge/split return output references accepted by attach, alongside selected existing document IDs. Strict earlier-output indexing, unique names, 20 total operations and existing 4-file/128 KiB per file/256 KiB total limits. Preview shows final document title, destination and exact bytes. After explicit digest approval, revalidate scope and snapshots; stage document changes, new private files, attachment records and one receipt in the same database transaction. Final document fingerprints include newly attached files. All-or-nothing logical undo validates document fingerprints/recovery revisions and every attachment before mutation; restore updates, Trash new documents and detach exact generated attachments. Physical removal occurs after confirmed commit with retryable cleanup. File-only receipts and legacy document-only plans remain compatible. No new schema, dependencies, container, deployment or multiuser changes. Isolated execution remains disabled until independent real-runtime acceptance.

Evidence:
- Local: 168 backend tests passed, 3 optional live PostgreSQL skipped; 10 new combined-plan cases cover preview/apply/undo, backup/migration, rollback, later edit and stale source refusal, output index validation, merge/split mapping and fixed payload SDK. 16 frontend tests passed; TypeScript/Vite production build and UDA manifest verification passed. Isolated browser fixtures passed mixed preview, byte review/download, approval, exact indexed receipt download link, undo and cleanup retry and prior regressions. Existing warnings remain.
- [x] ForgeBridge exact-head CI passed at 4861b778ee4ff1bc7a40d67016b35374872d8858; PR #35 merged at 5f79f5843e4ddf6d561cd14a7ef787ad5ef6a5c4.
- [ ] Real Podman, live PostgreSQL and deployed/UDA acceptance.


### DEV-031 — Notes 3 Phase 3D.1: explicit inline equation preview
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev031-inline-equations
Depends on: DEV-015 and DEV-029H merged.
Integration status: targeted isolated syntax/options tests passed; actual Markdown/API, export and browser regression pending ForgeBridge/independent acceptance.

Requirement: show inline mathematics in the v3 Markdown editor and comparison previews without interpreting ordinary currency as mathematics. Preserve exact stored Markdown and readable exports. Reuse the existing local KaTeX dependency and restrictions.

Implementation: explicit `\(P=VI\)` inline syntax in prose, using Python Markdown inline processor after code and before escapes. Sanitized text-only span preserves the complete delimited TeX in non-JS clients, HTML, Word and PDF. Local KaTeX renders only recognised spans in the shared v3 Preview; detached-element rendering preserves source on failure. Same untrusted settings and isolated macros as fenced display equations; up to 10,000 characters per recognised formula, 100 formulas per pane, no newline or nested delimiters. Dollar syntax is intentionally not interpreted due to currency ambiguity. Unmatched/oversized delimiters follow ordinary Markdown handling; source itself is unchanged. Code blocks and inline code stay literal. Complex Markdown contexts (e.g. pipe characters in tables) follow the existing Markdown parser. v2 and formatted exports retain inline TeX as text, not native equations or embedded pictures; existing fenced display export remains supported. Capability registry v1.6 documents actual support for the AI assistant; no new packages, database, container, permissions or deployment changes.

Evidence:
- Files: notes_app/inline_math.py, services.py, knowledge.py; frontend/src/inlineMath.ts, blocks.ts, main.tsx; tests/test_inline_math.py, test_app.py, test_document_export.py, test_knowledge.py, frontend/src/inlineMath.test.ts, workspace.test.ts, frontend/tests/browser-smoke.mjs.
- Local: 3 Python syntax tests and 2 frontend tests passed, plus 16 comparison unit checks; Python compilation and browser syntax passed. Added actual Flask Markdown rendering/sanitization, HTML/Word/PDF source retention, knowledge registry and browser render/fallback cases. The reset environment lacks installed Flask/Markdown/Node dependencies, so full API, export, build, and browser execution await ForgeBridge/independent acceptance.
- [x] ForgeBridge exact-head CI passed at db89f5837720a97999ee8bedb009afed89e4b8f9; PR #44 merged at 63b90aac97c78148decc5aeac332ffb4d07cdd8c.
- [ ] Actual browser (including both comparison panes), UDA and Word/PDF visual acceptance. Dollar-delimited syntax, native/rendered inline exports, richer math editor and full renderer parity remain future work.


### DEV-032 — Notes 3 Phase 4A.3.1: rendered inline equations in formatted export
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev032-inline-equation-export
Depends on: DEV-018 and DEV-031 merged.
Integration status: isolated real DOCX/PDF generation and HTML layout tests passed on synthetic parsed trees; full API, renderer/browser and independent UDA/Word/PDF visual acceptance pending.

Requirement: preserve inline math in formatted Word, PDF and HTML outputs without requiring a fenced display block. Continue using existing local renderer, revision-bound export approval and resource limits.

Implementation: preserve only the exact inline-equation class through the export sanitizer, recognise text-only spans with bounded explicit TeX delimiters, and append inline candidates after existing technical blocks and own-attachment candidates. Prior graphic indexes/priority stay stable; only remaining slots in the existing 16-graphic cap are used for inline equations. Manifest sends exact formula text (without wrapper) and marks inline-math kind. Existing local KaTeX/native MathML raster path uses inline mode, reduced padding and a 420×96 CSS-pixel readability bound; failed rendering requires confirmation of source fallback. Server validates and normalizes received PNGs through unchanged asset/revision guards. Embed small inline pictures in sentences without block captions; exact delimited TeX is HTML alt text and Word picture description. PDF contains raster graphics, not selectable/native or guaranteed accessible equations; Markdown remains authoritative. Oversized, failed, omitted or disabled graphics retain literal source. Quick exports and v2 remain source-based. Shared pre-existing asset byte/count limits, no external fetch, no persistence, no AI calls, no new dependencies, container, permission or deployment changes. Capability registry v1.7 describes scope.

Evidence:
- Files: notes_app/inline_math.py, document_export.py, export_graphics.py, knowledge.py; frontend/src/exportGraphics.ts, ExportDialog.tsx; tests/test_inline_export.py, test_export_graphics.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 3 synthetic-tree unit/integration cases passed using real image validation, Word and PDF generation and HTML output, plus 3 Python inline syntax and 18 focused TypeScript tests, Python compilation and JS/TS syntax. The reset environment lacks installed Flask, Markdown, Bleach and frontend dependencies; pure tree tests isolated those imports, and did not exercise the Markdown parser, API or actual browser renderer. Added real API manifest, exact revision, quick/enhanced export and browser cancellation/approval/failure regressions for ForgeBridge/independent acceptance.
- [x] ForgeBridge exact-head CI passed at 973d840eeb8ffa540cd513ec1cc8e8270309a1c8; PR #45 merged at 9a95b26a8b6104f82a517f8a0a28df1dfa61dfeb.
- [ ] Full browser rasterization, actual Word/PDF visual layout and UDA acceptance. Native editable equations, exact baseline fidelity, complex tables and full Markdown parity remain future work.


### DEV-033 — Notes 3 Phase 3D.2: strikethrough and definition-list rendering
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev033-markdown-formatting
Depends on: DEV-004/016, DEV-032 merged.
Integration status: isolated syntax and real HTML/Word/PDF synthetic-tree tests passed; actual Markdown parser/API, full build, browser/UDA and visual acceptance pending.

Requirement: improve Markdown formatting parity for technical documents and glossaries. Preserve stored Markdown, provide simple double-tilde strikethrough and colon-indented definition lists in preview and exports, and update AI reference guidance.

Implementation: bounded single-line `~~text~~` Markdown inline extension after standard code/escaping/links/HTML and before emphasis, with escaped tildes and longer fences left literal. Built-in Python Markdown definition-list extension activated. Permit only additional semantic del/dl/dt/dd tags in existing sanitizers (no new attributes or active controls); v3 shared preview styles terms and definitions. HTML/PDF use semantic elements and explicit CSS, Word uses native struck text, bold terms and editable indented definition paragraphs, including separate loose paragraphs and nested blocks where supported. Saved Markdown, AI approval, quick versus enhanced export and revision/asset checks unchanged. No new packages, permissions, database, CI container or production changes. Registry v1.8 records partial parity and limitations. Unsupported complex inline contexts/other HTML formatting and visual fidelity remain future work.

Evidence:
- Files: notes_app/markdown_formatting.py, services.py, document_export.py, knowledge.py; frontend/src/style.css; tests/test_markdown_formatting.py, test_app.py, test_document_export.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 2 new isolated syntax/synthetic-tree tests (real HTML, DOCX, PDF engines), 6 prior inline/export tests and 18 focused frontend tests passed; Python compilation and browser script syntax passed. Initial PDF text assertion missed a ligature; normalized extracted text with NFKC, then passed. Flask/Markdown/Bleach and frontend dependencies remain unavailable locally; synthetic export tests isolate imports and do not exercise the real Markdown parser or browser. Added API sanitization, escaped/code syntax, actual Markdown-to-export and browser smoke regression cases for ForgeBridge and independent acceptance.
- [x] ForgeBridge exact-head CI passed at acd8d7bbeaade2e35941c95d698767752fe2526c; PR #46 merged at 34972297bf73bc8cd5376d7ae2538bbf5ed3196e.
- [ ] Actual browser/Word/PDF visual and UDA acceptance. Read-only task lists, footnotes, extended formatting and comprehensive parity remain future work.


### DEV-034 — Notes 3 Phase 3D.3: read-only Markdown task lists
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev034-task-list-preview
Depends on: DEV-004/016, DEV-033 merged.
Integration status: isolated task tree/real export and focused frontend tests passed; Flask parser/API, full build and independent browser/UDA/visual acceptance pending.

Requirement: render conventional Markdown task lists in normal and comparison previews, preserve status in exports and avoid bypassing explicit edit/save approval.

Implementation: pre-inline Markdown tree processor detects exact leading `[ ]`, `[x]` or `[X]` followed by whitespace or end in actual ordered/unordered list items, including tight, loose and nested list nodes. Wrap the literal state in a known sanitized span, leaving surrounding Markdown inline parsing and saved source untouched. Do not interpret standalone bracket text, escaped brackets, inline/fenced code or unknown markers. Shared v3 Preview upgrades validated text-only markers within list items to labelled disabled native checkboxes; no event handlers, data writes, source mapping or task database. Edit source and explicitly save to change status. Notes v2 and static HTML/Word/PDF preserve readable ASCII state markers; HTML/PDF style the known marker, Word remains editable text, not interactive form controls. Existing authorization, AI review, revision and export guards unchanged. Registry v1.9 describes behavior for the AI. No packages, database, CI container, permission or deployment changes.

Evidence:
- Files: notes_app/task_lists.py, services.py, document_export.py, knowledge.py; frontend/src/taskMarkers.ts, taskMarkers.test.ts, workspace.test.ts, main.tsx, style.css; tests/test_task_lists.py, test_app.py, test_document_export.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 2 new isolated task-marker tree/real HTML, DOCX, PDF export tests, 8 prior focused Python tests, 19 frontend unit tests (1 new + 18 prior), Python compilation and browser script syntax passed. Reset environment briefly unavailable then recovered; installed Flask/Markdown/Bleach and frontend dependencies still unavailable. Isolated synthetic tests do not exercise actual Markdown parser, full build or browser. Added real API and export regressions and browser disabled-state/source checks for CI and independent acceptance.
- [x] ForgeBridge exact-head CI passed at e464b12b5c4cf17f1972384a0d451f7b17f2e1be; PR #47 merged at 8d6f6630a9bd1989e1f3a49ac0c24735662c06ac.
- [ ] Actual browser normal/comparison, v2/UDA and Word/PDF visual acceptance. Interactive draft-bound task toggling, footnotes and extended Markdown parity are later work.


### DEV-035 — Notes 3 Phase 3D.4: static Markdown footnotes
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev035-footnotes
Depends on: DEV-004/016, DEV-034 merged.
Integration status: focused tree and real Word/PDF/HTML engine checks passed; actual Markdown parser/API, build and independent acceptance pending.

Requirement: render Markdown footnote references and definitions consistently in preview and formatted export, without changing stored documents.

Implementation: enable the existing Python Markdown footnotes extension, then normalize parser-generated numbered references to visible bracketed superscripts and remove generated backlink anchors after numbering and duplicate handling. Keep the ordered definition list with an explicit Footnotes heading and sanitized inline formatting. Both normal and comparison previews use the shared renderer; no duplicate fragment IDs, cross-pane navigation or active controls. HTML/PDF render superscript text and ordered definitions; Word uses editable superscript runs and numbered endnote paragraphs. Static endnotes are not native Word footnotes, page-bottom notes or clickable links; complex multi-paragraph Word layout follows the existing list exporter and is not guaranteed. Update AI capability registry v1.10. Saved Markdown, authorization, AI approval and export guards remain unchanged; no dependency, container, deployment or database change.

Evidence:
- Files: notes_app/footnotes.py, services.py, document_export.py, knowledge.py; tests/test_footnotes.py, test_app.py, test_document_export.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 2 new tree/real export tests and 10 previously focused Python tests passed; 19 focused frontend tests, Python compilation and browser script syntax passed. Local Flask/Markdown/Bleach and frontend dependencies are absent, so the isolated tree tests do not exercise actual Markdown parsing, API or browser. Added actual parser/API, formatted export, registry and browser regression checks for CI and independent acceptance.
- [x] ForgeBridge repair-head CI passed; PR #48 merged (see remediation below).
- [ ] Actual browser normal/comparison, UDA and Word/PDF visual acceptance. Extended Markdown formatting and full parity remain future work.

#### DEV-035 CI remediation
- ForgeBridge job 266 reported failure on exact head 2b3a47c85533479e08a1190222761f61aa16d87f. The dashboard has no detailed log for this job; do not claim the precise failing assertion was confirmed from CI.
- Reproduced a Word export regression with the real upstream Python-Markdown 3.11.4 source in an isolated temporary test directory: the loose footnote list contained serialization whitespace, causing a line break between the number and text. Removed parser-only backlink spacing and ignored structural list whitespace around block elements in Word, preserving ordinary inline spacing.
- Verified actual parser output and real DOCX/PDF generation for the failing scenario locally with sanitizers isolated; all 12 focused Python regressions passed and Python compiled. Added whitespace-specific fixtures and an exact paragraph assertion. Full Flask/Bleach and frontend acceptance remain unavailable in this environment. ForgeBridge exact-head CI passed on 4f55540d4806371c47df25edff39e8c48eb73786; PR #48 merged at 8aae0fb24c7351d693f0bbba92c57c68f9bf8c1f. Independent browser/UDA and visual acceptance remains pending.


### DEV-036 — Notes 3 Phase 3D.5: extended inline formatting
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev036-inline-formatting
Depends on: DEV-004/016, DEV-035 merged.
Integration status: focused syntax/tree and actual upstream Markdown-to-Word/PDF tests passed; full sanitized API/build and independent browser/UDA/visual acceptance pending.

Requirement: add readable highlight, underline, subscript and superscript across technical-document preview and formatted export without changing authoritative Markdown.

Implementation: explicit <mark>, <u>, <sub>, <sup> inline tags and bounded single-line ==text== shorthand for highlights, after code/escaping/link/raw HTML handling and before emphasis. No arbitrary custom attributes, styles, scripts, additional HTML controls or ambiguous tilde/caret subscript syntax. The shared sanitizer retains only the three additional semantic tags (sup already allowed for footnotes), the formatted export sanitizer preserves them without attributes, and shared preview CSS provides legible highlighting in both themes. Word uses native editable highlight, underline and vertical alignment runs; nested formatting propagates, inner vertical alignment takes precedence and formatting does not leak to neighbouring text. HTML/PDF use semantic markup and explicit CSS; PDF visual fidelity is dependent on its engine. Original Markdown, AI review safeguards, isolation and version-bound export unchanged. Registry v1.11 and README describe syntax. No new packages, database, authorization, CI container or deployment changes.

Evidence:
- Files: notes_app/markdown_formatting.py, services.py, document_export.py, knowledge.py; frontend/src/style.css; tests/test_markdown_formatting.py, test_document_export.py, test_app.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 14 focused Python tests (2 added) and two real Markdown parser-to-export regressions (including prior footnotes) passed, using upstream Python-Markdown 3.11.4 in temporary test files and real DOCX/PDF engines, with Flask and Bleach imports isolated. Actual parser confirmed nested emphasis, escapes and literal inline code. 19 focused frontend unit tests, Python compilation and browser script syntax passed. Actual sanitizer, full application/build, browser normal/comparison and visual acceptance remain pending; added API and browser regressions.
- [x] ForgeBridge exact-head CI passed on a46e19e337b428d71351939b63583a27f4bc181f; PR #49 merged at dcd203c59816d549c538a0ff7fecf92675bbec2a.
- [ ] Independent UDA, browser and Word/PDF visual acceptance. Further standards, interactive task toggles and complete renderer parity remain future work.


### DEV-037 — Notes 3 Phase 3D.6: labelled Markdown callouts
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev037-callouts
Depends on: DEV-004/016, DEV-036 merged.
Integration status: focused tests and actual Markdown-to-Word/PDF rendering passed; sanitized API/build and independent browser/UDA/visual acceptance pending.

Requirement: label and style five conventional Markdown callout types in normal/comparison preview and formatted exports, without changing authoritative Markdown.

Implementation: recognize standalone [!NOTE], [!TIP], [!IMPORTANT], [!WARNING], [!CAUTION] case-insensitively on the first line of a parsed blockquote before inline resolution. Preserve ordinary quotes, unknown/escaped/code markers, list and paragraph content. Python-Markdown normally combines adjacent blockquotes across unquoted blank lines; a narrowly scoped subclass of its existing quote processor maintains a boundary when one side is a callout while retaining quoted blank lines and ordinary quote merging. Insert fixed bold labels and exact allowlisted blockquote classes. Both sanitizers permit only those classes and no arbitrary attributes or styling on quotes. Shared CSS gives distinct accent colours in both themes; HTML/PDF use semantic quotes and compatible fixed CSS; Word uses editable bold coloured label paragraphs, indentation and keep-with-next. Nested complex layout and PDF visual fidelity are not guaranteed; no custom titles or collapsible state. Registry v1.12 documents syntax for the AI. No new dependencies, schema, authorization, CI container or deployment changes.

Evidence:
- Files: notes_app/callouts.py, services.py, document_export.py, knowledge.py; frontend/src/style.css; tests/test_callouts.py, test_document_export.py, test_app.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 17 focused Python tests (3 added), three actual Markdown parser-to-export regression cases (callout, footnotes, extended formatting), and five adjacent callout parser checks passed using upstream Python-Markdown 3.11.4 temporary source and real DOCX/PDF engines with Flask/Bleach imports isolated. Initial parser investigation exposed adjacent blockquote merging and MuPDF rejection of an attribute-prefix CSS selector; corrected both and reran without those errors. Added actual API boundary, sanitizer, export and browser cases for CI and independent acceptance. 19 focused frontend unit tests, Python compilation and browser script syntax passed. Full integrated API/build/visual and UDA acceptance pending.
- [x] ForgeBridge exact-head CI passed on 3601fe8fce1caec6cdf718fe8565fe68ddb1403e; PR #50 merged at 30bccf7f4c4d67e59a275b764d063c3ef4a41024.
- [ ] Independent normal/comparison browser, UDA and visual acceptance.


### DEV-038 — Notes 3 Phase 3D.7: collapsible Markdown sections
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev038-collapsible-sections
Depends on: DEV-004/016, DEV-037 merged.
Integration status: focused and actual Markdown-to-HTML/Word/PDF checks passed; sanitized API/build and independent browser/UDA/visual acceptance pending.

Requirement: let authors fold supporting content in normal and comparison previews while ensuring formatted exports never omit content because a section is closed.

Implementation: allow native details/summary and only the boolean open attribute in the shared preview sanitizer (no event, style, ID, group name or custom attributes). Enable the existing Python-Markdown md_in_html extension for opt-in Markdown body parsing in HTML containers with markdown="1"; this also enables explicit markdown attributes on other supported HTML containers, all still sanitized. Native disclosure is local to each preview, resets on re-render and does not write to the source or database. CSS provides clear labels and keyboard focus. Export sanitizer keeps details/summary without open or other attributes; HTML/PDF always flatten to static expanded sections with bold summaries, and Word recursively exports editable bold label paragraphs with keep-with-next and full contents. Nested details and common lists, tables and code are retained; complex nesting/layout and actual in-collapsed-section technical graphics visual fidelity need independent review. No persisted expansion state, grouped controls, new libraries, schema, permissions, CI container or deployment changes. Registry v1.13 and README explain the contract.

Evidence:
- Files: notes_app/services.py, document_export.py, knowledge.py; frontend/src/style.css; tests/test_collapsible.py, test_document_export.py, test_app.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 18 focused Python tests (1 new) and four actual upstream Python-Markdown 3.11.4-to-Word/PDF regression cases (new collapsed sections and prior callouts, extended formatting, footnotes) passed, real export engines with Flask/Bleach isolated. Nested closed/open section, editable label, retained table cell and code block verified in synthetic tree/real exports. 19 focused TypeScript tests, Python compilation and browser script syntax passed. Added actual sanitizer, export, registry and native browser toggle/source-immutability checks for CI and independent acceptance; full API/build/browser and visual/UDA acceptance remain pending.
- [x] ForgeBridge exact-head CI passed at f399c30a28b10ce3ffb1d440d8b2dec441704140; PR #51 merged at 9231fe3ed3d5327fa5c93fd33944a72c940ea415.
- [ ] Independent UDA, browser normal/comparison and visual acceptance.


### DEV-039 — Notes 3 Phase 3D.8: generated contents and print page breaks
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev039-document-layout
Depends on: DEV-004/016, DEV-038 merged.
Integration status: focused tests and actual Markdown-to-HTML/Word/PDF checks passed; full sanitized API/build and independent visual/UDA acceptance pending.

Requirement: explicit source-controlled document contents and print pagination markers, shared by preview and formatted outputs; preserve stored Markdown.

Implementation: early top-level tree processing recognizes exact standalone [TOC] and [PAGEBREAK] paragraphs before escaping/inline resolution. First TOC only, up to 200 nonempty top-level Markdown headings with bounded labels and a visible truncation notice. Late tree processing creates a static nested contents list in document order, removing private parser placeholders from labels. No generated fragment IDs, cross-pane navigation, Word automatic field or page-number entries. Breaks require preceding/following root blocks and are not interpreted at the start/end or next to another break. Preview uses a labelled separator. Export sanitizer preserves exactly the two known class names; exact text-only break nodes become native Word breaks and static HTML/CSS print or PDF page breaks; lookalike nodes containing other text do not discard content. Existing code, escaped and nested markers remain literal. PDF retains existing page count and character/graphic validation. Registry v1.14 and README describe scope. No dependencies, schema, authorization, CI container or deployment changes.

Evidence:
- Files: notes_app/document_layout.py, services.py, document_export.py, knowledge.py; frontend/src/style.css; tests/test_document_layout.py, test_document_export.py, test_app.py, test_knowledge.py.
- Local: 21 focused Python tests (3 added), five actual upstream Python-Markdown 3.11.4-to-export regressions, real Word break XML and PDF page/content placement checks passed; Flask/Bleach isolated. 19 focused frontend unit tests and Python compilation passed. Added actual sanitizer/parser/export and registry checks for ForgeBridge. Full build, API, browser and actual print/pagination visual acceptance pending.
- [x] ForgeBridge exact-head CI passed at fb39cdbae07fdb68c55e50ad0fe0c4eb231f4341; PR #52 merged at b17bad80b1d0ae0bf4832348b807caba4b141b76.
- [ ] Independent browser normal/comparison, UDA and Word/PDF/printed HTML visual acceptance. Linked navigation and editable automatic Word TOC fields remain future work.

### DEV-040 — Notes 3 Phase 3D.9: pane-scoped contents navigation
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev040-toc-navigation
Depends on: DEV-039 merged.
Integration status: focused parser/export and frontend checks passed; integrated ForgeBridge and independent acceptance pending.

Requirement: navigate an explicit [TOC] in normal and comparison previews and standalone HTML output without altering Markdown or using global preview fragment identifiers.

Implementation: assign bounded canonical positional keys to generated root heading targets and text-only contents entries. Both sanitizers validate key values. Bind native keyboard-accessible buttons to unique heading targets inside the same preview host; ambiguous or invalid targets remain inert. Focus the target and scroll the preview, preserving existing comparison scroll synchronization and leaving the URL and source unchanged. Standalone HTML produces matching generated fragment links and unique local heading IDs; raw supplied IDs do not pass the sanitizer. Word and PDF retain static contents and existing page breaks; native Word TOC fields and PDF links/page numbers remain future work. Registry v1.15 documents the feature. No dependencies, database, permissions, CI container or deployment changes.

Evidence:
- Files: notes_app/document_layout.py, services.py, document_export.py, knowledge.py; frontend/src/tocNavigation.ts, tocNavigation.test.ts, workspace.test.ts, main.tsx, style.css; tests/test_document_layout.py, test_app.py, test_document_export.py, test_knowledge.py; frontend/tests/browser-smoke.mjs.
- Local: 22 focused Python tests and five actual Python-Markdown 3.11.4 parser-to-export regressions passed using real export engines with Flask/Bleach imports isolated; verified repeated heading titles get distinct targets. 20 focused TypeScript unit tests, Python compilation and browser script syntax passed. Added real API, export and browser cases for integrated CI and independent acceptance; full application/build/browser/visual acceptance not run locally.
- [x] ForgeBridge exact-head CI passed at 78b10e7a1b0767eb44a391fa6533a71537f1cc97; PR #53 merged at 59acca78388b35f018c1bdbdea80dc84e61f6c81.
- [ ] Independent normal/comparison browser, standalone HTML, UDA and visual acceptance.

### DEV-041 — Notes 3 Phase 3D.10: native Word TOC and PDF navigation
Status: ⏳ AWAITING ACCEPTANCE
Priority: Medium
Owner/Agent: ChatGPT
Branch: notes-v3-dev041-native-export-navigation
Depends on: DEV-040 merged.
Integration status: focused structural and real export checks passed; integrated CI and independent Word/PDF reader acceptance pending.

Requirement: extend explicit [TOC] navigation into exported Word and PDF documents without document source changes or external references.

Implementation: reuse validated unique generated heading targets. Word creates native internal bookmarks and linked cached contents paragraphs, wrapped in a native TOC field using Heading 1–6 styles. No automatic field update: the cached list is usable on opening and the authors can use Update Field / Update entire table for current page numbers and headings. Word's recalculation may include additional nested headings and entries beyond the original 200-heading limit. PDF uses MuPDF Story element positions during each actual page placement to map generated heading IDs to page coordinates and generated internal link rectangles to matching targets; it builds normalized-level hierarchical bookmarks and internal GOTO annotations after existing text and graphic completeness checks. Repeated headings resolve structurally, not via text matching; raw external links retain prior text treatment. No generated navigation without an explicit valid TOC; unresolved targets remain static. PDF entries do not show printed page numbers. Registry v1.16 documents the user and AI contract. No new dependencies, schema, authorization, container or deployment changes.

Evidence:
- Files: notes_app/document_export.py, knowledge.py; tests/test_document_layout.py, test_document_export.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md.
- Local: 24 focused Python tests and five real Python-Markdown 3.11.4 parser-to-HTML/Word/PDF regressions passed with real python-docx 1.2.0 and PyMuPDF 1.26.6; Flask/Bleach imports isolated. Verified Word field structure, bookmark pairing, cached links, repeated headings, no-TOC behavior, PDF outline hierarchy and GOTO links on two pages. Python compilation passed. No Word application field refresh or PDF reader visual acceptance performed locally.
- [x] ForgeBridge exact-head CI passed at af78e2fbe19de9214c05f7e27374c416e6856dea; PR #54 merged at 57ecd5e7ba05a3c5b2ecb3354c02e225c33cb0b3.
- [ ] Independent Word field refresh and link navigation, PDF viewer outline/link and UDA acceptance.

### DEV-042 — Notes 3 Phase 3D.11: source-controlled document metadata
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev042-document-metadata
Depends on: DEV-041 merged.
Integration status: focused parser and real formatted export checks passed; ForgeBridge API/build and independent acceptance pending.

Requirement: support explicit front matter as document properties in preview and formatted outputs, without modifying library metadata or introducing a general YAML loader.

Implementation: recognize only an exact opening delimiter at source start and bounded (4096 characters) closing delimiter, one allowlisted lowercase scalar field per line, no duplicate keys or unsupported header items. Supported title, author, subject, description, keywords, ISO date, version and status are text up to 255 characters, with quoted strings and comma-separated keyword text. Unsupported/malformed headers remain entirely ordinary Markdown; no partial consumption, YAML objects, comments, aliases, collections or nested data. Shared preview inserts a safe escaped property table before the rendered body; formatted exports preserve that table. HTML includes escaped metadata tags; Word sets native title, author, subject, comments, keywords, version and content status; PDF sets title, author, subject and keywords. Declared date is visible, not a filesystem or file metadata timestamp. Library title remains the visible export heading and actual note identity, while declared title is a file property; no changes to note title, tags, ownership or saved Markdown. Markdown download inserts the standard library heading after recognized front matter instead of before it. Registry v1.17 explains support for the user and AI. No dependencies, schema, permissions, CI container or deployment changes.

Evidence:
- Files: notes_app/document_metadata.py, services.py, routes.py, document_export.py, knowledge.py; tests/test_document_metadata.py, test_app.py, test_document_export.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md.
- Local: 27 focused Python tests and six actual upstream Python-Markdown 3.11.4 parser-to-export regression cases passed, with real Word/PDF engines and Flask/Bleach imports isolated. Verified strict fallback, CRLF source preservation, HTML escaping, native Word/PDF properties and property table. Python compilation passed. API and actual browser/file viewer/UDA acceptance pending.
- [x] ForgeBridge exact-head CI passed at 3c15ca71f0f61dd09c1e6699956d63013bfce405; PR #55 merged at b09326cad55e7c18f254338b896e6b230ffb5f15.
- [ ] Independent preview, Markdown round-trip, formatted file property and UDA acceptance.

### DEV-043 — Notes 3 Phase 4A.4.1: built-in export templates and cover options
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev043-export-profiles
Depends on: DEV-042 merged.
Integration status: focused and actual parser/export checks passed; integrated API/frontend and independent visual acceptance pending.

Requirement: reusable baseline export styles, separate optional title cover, simple organisation branding and footer with existing page controls; preserve default quick export and source.

Implementation: add strict allowlisted Standard/Corporate/Technical report presets to the existing revision-bound layout options. Fixed palette and 10/11 pt body size; native Word heading styles and header cell shading; shared fixed HTML/PDF styles. Default Standard preserves original styling. Cover uses library title and optional brand followed by an explicit print/Word/PDF page break; document content/metadata remains unchanged. Optional printable ASCII organisation and footer text (60 characters max each) avoids unsupported standard PDF footer glyphs; values are escaped, never markup or CSS. Word uses native footer text and page field; PDF adds bounded repeated footer and page numbers, errors rather than silently truncating an overly wide footer. HTML has static footer and print cover break, not running headers/footers. TOC and graphic validation continue to use actual layout. Formatted export dialog offers local per-download options; no profile persistence, external logos or arbitrary template files in this increment. Registry v1.18 explains scope. No dependencies, database, authorization, CI container or deployment changes.

Evidence:
- Files: notes_app/document_export.py, knowledge.py; frontend/src/ExportDialog.tsx, frontend/tests/browser-smoke.mjs; tests/test_export_profiles.py, test_export_graphics.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md.
- Local: 30 focused Python tests and six actual upstream Python-Markdown 3.11.4 parser-to-export regression cases passed with real Word/PDF engines and isolated Flask/Bleach imports. Verified PDF 2-page cover and correct shifted TOC/bookmark/link target, repeated footer and page numbering, editable Word style/shading/page break/footer field and escaped HTML, strict invalid layout rejection. Added actual API and browser cases for integrated and independent acceptance. Python compilation, browser script syntax and 20 focused frontend unit tests passed. Full npm test could not start in the partial local checkout because the existing tables.ts module is absent; full checkout CI remains necessary. Word pagination and visual appearance, full API/build/browser and UDA acceptance remain pending.
- [x] ForgeBridge exact-head CI passed at ee3f384590d9dff0c6d6c59e62f46f07b10fb995; PR #56 merged at 19d678f9c3db6988dfd19f02186149d87dde8eb7.
- [ ] Independent actual Word/HTML print/PDF and browser/UDA acceptance.

### DEV-044 — Notes 3 Phase 4A.4.2A: saved export profile library
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev044-saved-export-profiles
Depends on: DEV-043 merged.
Integration status: focused frontend tests and browser script syntax passed; full CI and independent browser/UDA acceptance pending.

Requirement: explicitly save, edit, select, delete, default and transfer formatted export configuration while retaining normal export behavior and avoiding a database migration.

Implementation: version-1 bounded browser-local library (30 profiles and 128 KiB JSON imports), keyed by app base path and confirmed Notes identity, not a security boundary or shared server storage. Save and update explicitly snapshot only the allowlisted validated export settings (format, paper, orientation, margin, header/numbers, graphics, preset, cover, brand/footer). Name uniqueness is case-insensitive; delete confirms, default rename follows and default removal clears. Default is applied on opening Formatted export only; quick exports unchanged. Import JSON is validated before confirmation and merged atomically, rejecting conflicts, malformed items, unknown fields and over-limit imports; incoming defaults are not applied. JSON download contains only profile settings and names. Check expected raw storage state before writes to avoid overwriting changes from another tab; storage failures and invalid stored JSON do not silently erase data or block ordinary export. Branding/footer/name fields are local plaintext, so warn against sensitive values on shared browsers. No new server API, database, authorization, dependencies, container or deployment changes. Server-synchronised profiles, configurable typography/colours and safe logo attachments are future work. Registry v1.19 explains support.

Evidence:
- Files: frontend/src/exportProfiles.ts, exportProfiles.test.ts, ExportDialog.tsx, main.tsx, style.css, workspace.test.ts, frontend/tests/browser-smoke.mjs; notes_app/knowledge.py, tests/test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md.
- Local: 24 focused Node TypeScript tests passed (four new profile validation, CRUD/default, import/cap and storage isolation/stale write tests); browser regression script syntax passed. Added normal browser save/default/reopen/JSON download/delete flow for independent acceptance. Full frontend npm test/build requires complete checkout and installed dependencies (partial local workspace lacks existing tables.ts); no actual browser, integrated build/API/UDA or visual acceptance claimed.
- [x] ForgeBridge exact-head CI passed at 924ff399016e030dcfefbdb672963d48537d0ab3; PR #57 merged at 2917348058f0620fba8890a9418ac39e55823647.
- [ ] Independent browser profile operations, JSON transfer and UDA acceptance.

### DEV-045 — Notes 3 Phase 4A.4.2B: custom export appearance and style sample
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev045-export-appearance
Depends on: DEV-044 merged.
Integration status: focused Node/Python and actual export engine checks passed; integrated CI and independent browser/visual acceptance pending.

Requirement: tune exported document appearance with reusable settings and immediate visual feedback, without changing source, standard preview or existing profiles.

Implementation: extend revision-bound layout and validated browser storage with optional six-digit RGB heading and table-header colours, allowlisted default/sans/serif/monospace fonts, default or 9–14 pt body font size, left/centre cover alignment. Validate colour contrast at 4.5:1 against white or dark body text in both client and server; reject malformed colours, remote fonts, arbitrary CSS and invalid options. Reset overrides to selected preset. Word native styles and header shading, fixed HTML/PDF CSS with generic font families; code/graphics/callout-specific formatting retained. Explicit Word font assignment removes heading theme fonts for selected families, while actual font availability and pagination depend on the format. Formatted export dialog includes live white-surface style sample of title/branding, example body and table, footer, colour/font and alignment; not full-document rendering or exact pagination. Main Markdown preview remains source-based; full-document styled preview and logo assets follow. Strict profile schema version 2 migrates version 1 without losing prior settings or applying imported defaults; persisted settings only change upon explicit profile writes. Quick exports unchanged. Registry v1.20 documents scope. No dependencies, schema, permissions, container or deployment changes.

Evidence:
- Files: notes_app/document_export.py, knowledge.py; frontend/src/exportProfiles.ts, exportProfiles.test.ts, ExportDialog.tsx, style.css; frontend/tests/browser-smoke.mjs; tests/test_export_profiles.py, test_export_graphics.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md.
- Local: 31 focused Python tests, six actual upstream Python-Markdown parser-to-export regressions with real DOCX/PDF engines and isolated Flask/Bleach, 25 focused Node TypeScript tests (including strict version-1 migration and custom styles), compilation and browser script syntax passed. Verified real PDF span colour and 13 pt body size, DOCX native font/size/colour/shading/cover alignment, strict contrast and injection rejection. Added integrated API and browser sample/profile persistence regressions. Full frontend/API build and independent browser/Word/PDF visual and UDA acceptance remain pending.
- [x] ForgeBridge exact-head CI passed at 528c2e71dbfc129fcc4d2e4f1dbf44428e118820; PR #58 merged at c628f44ac3927a715868486a918becff6a14e2b5.
- [ ] Independent browser sample/appearance, Word/PDF visual comparison and UDA acceptance.

### DEV-046 — Notes 3 Phase 4A.4.2C: full-document PDF print-layout preview
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev046-print-layout-preview
Depends on: DEV-045 merged.
Integration status: focused real PDF page raster and TypeScript checks passed; full CI/API/browser and independent acceptance pending.

Requirement: display actual formatted saved-document pages with the selected export profile, without modifying the document or replacing Markdown/AI comparison editing.

Implementation: Print layout toolbar action opens a read-only split settings/preview dialog; Formatted export also offers Generate print preview. Reuse existing scoped and revision-bound enhanced export route with a new preview format and exact one-based page parameter (1–200). Generate the complete validated PDF using the same layout and graphics pipeline, then rasterize one requested page via existing PyMuPDF to an in-memory RGB PNG (max edge 1600 px and 4 MiB), return private no-store image with matching page count/number headers. No arbitrary PDF upload or new route capability. Navigation retains the confirmed graphics payload in dialog memory and revalidates the revision on every server request; full PDF regeneration per page is deliberately bounded, not a persistent server cache. A prepared matching snapshot can also feed PDF download. Settings/revision/identity key hides stale previews, invalidates navigation and releases replaced/closed object URLs; only the current page image is displayed, no output or source is stored in the profile. Explicit generate is required after changes. Preview is actual PDF pagination; HTML/Word may differ. No database, dependencies, permissions, container or deployment changes. Registry v1.21 explains scope. Corporate logo follows.

Evidence:
- Files: notes_app/print_preview.py, routes.py, knowledge.py; frontend/src/printPreview.ts, printPreview.test.ts, ExportDialog.tsx, main.tsx, style.css, workspace.test.ts; frontend/tests/browser-smoke.mjs; tests/test_print_preview.py, test_export_graphics.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md.
- Local: 33 focused Python tests with real Word/PDF engines and synthetic trees (Flask/Bleach isolated), 27 focused Node TypeScript tests, Python compilation and browser script syntax passed. Verified real landscape two-page cover/body raster, page bounds and distinct images; exact snapshot and bounded PNG response metadata; added API stale revision, invalid page, scoped note and no-mutation tests plus browser first/next page and settings invalidation flow. The restarted local partial environment lacks the full app dependencies and temporary Markdown parser source, so no actual parser-to-export, full frontend build/API/browser or independent visual/UDA acceptance claimed this increment.
- [x] ForgeBridge exact-head CI passed at 754fa5391018d764646cc4dd8452251280ee6306; PR #59 merged at fe46a572733348b8dd764215d641437e0ccfff5b.
- [ ] Independent actual PDF/preview comparison, browser/UDA acceptance and long-document performance.

### DEV-047 — Notes 3 Phase 4A.4.2D: corporate logo and cover metadata summary
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev047-corporate-logo
Depends on: DEV-046 merged.

Implementation: select one explicit local PNG/JPEG raster up to 1 MiB and normalized 1200 px edge, using the existing image normalizer and aggregate graphics budget. No remote fetch, file path or executable image. Render bounded logo on cover or first page using HTML embedded PNG, native Word image and PDF raster archive; optional cover summary uses declared subject, author, date, version and status, shortened on the cover only. Both choices are temporary dialog settings, not saved in profiles. Print-layout snapshot invalidation includes logo and summary. Quick export, source and existing profiles remain unchanged. No recurring header logo, uploaded Word templates, schema, permissions, dependencies, container or deployment changes.

Evidence: 35 focused Python tests passed with actual Word/PDF and synthetic trees (Flask/Bleach isolated), including new logo, cover, raster preview and invalid input regressions. 28 focused Node TypeScript tests, Python compilation and browser script syntax passed. Added scoped API and browser regressions for independent acceptance. Registry v1.22. Full app build/API/browser and independent visual acceptance not performed locally.
- [x] ForgeBridge exact-head CI passed at a417a9dce56d7bdb713cb5e0e274d98f3150e9c1; PR #60 merged at 0d63eb9c2e34f4ddf20836483621f0194d219b26.
- [ ] Independent browser, Word/PDF/HTML visual and UDA acceptance.

### DEV-048 — Notes 3 Phase 4A.4.2E: reusable corporate branding and cover profiles
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev048-reusable-branding
Depends on: DEV-047 merged.

Implementation: browser-local export profile version 3 adds cover summary and optional explicitly saved corporate raster. Strictly migrate v1/v2 with existing settings and defaults preserved; new fields default false/null. Save/update requires opt-in and confirmation for logo persistence. Apply a full profile or reuse only its image; newly selected/reused logo is temporary unless opted in. Include saved images in portable JSON only with confirmation; incoming files never overwrite names or activate defaults. Validate canonical bounded base64 and MIME/signature on load/import/save; existing server independently validates actual image dimensions and bytes when exporting. Total library cap 2 MiB compact JSON, 30 profiles; quota errors and stale writes do not overwrite stored data. Existing identity/path scope retained; reset local settings and invalidate outstanding logo reads on scope changes. Preview invalidates on image or cover settings change. No document content, attachment ID, server storage, dependencies, database, container, or deployment changes. More advanced layout variants and server synchronisation remain future work.

Evidence: frontend/src/exportLogo.ts, exportProfiles.ts, exportProfiles.test.ts, ExportDialog.tsx; frontend/tests/browser-smoke.mjs; notes_app/knowledge.py, tests/test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md. 30 focused Node TypeScript tests passed, including v1/v2 migration, logo/summary round trip, hostile values, aggregate caps and atomic import; browser smoke syntax passed. Added browser default restore, JSON confirmation and reuse-only regression. Full application build and actual browser/independent visual/UDA acceptance pending; local partial workspace lacks installed frontend dependencies. Registry v1.23.
- [x] ForgeBridge exact-head CI passed at 10098bee8d706f518fbcda46191be22b0eb791d0; PR #61 merged at 03b26f55f9e95ac35b54e7c48d46cd719f48e153.
- [ ] Independent browser profile operations, visual and UDA acceptance.

### DEV-049 — Notes 3 Phase 4A.4.2F: advanced cover layout variants
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev049-cover-layouts
Depends on: DEV-048 merged.

Implementation: allowlisted Classic (current), Compact (reduced spacing and 18 pt title), Report (30 pt title and accent rule), plus optional bounded printable ASCII cover subtitle; apply to separate cover only. Native Word paragraphs and border; fixed HTML/PDF CSS; existing source, body styles, logo, metadata summary, alignment, colour and revision-bound print preview retained. Live sample reflects selected cover layout; actual PDF preview uses renderer. Version-4 local profiles migrate v1/v2/v3 strictly with classic/empty defaults, retain logos and other settings. No arbitrary CSS, uploaded templates, server profile storage, dependencies, schema, permissions, container or deployment changes.

Evidence: notes_app/document_export.py, knowledge.py; frontend/src/exportProfiles.ts, exportProfiles.test.ts, ExportDialog.tsx, printPreview.test.ts; frontend/tests/browser-smoke.mjs; tests/test_export_profiles.py, test_export_graphics.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md. 36 focused Python tests using actual Word/PDF engines and synthetic trees (Flask/Bleach isolated); 31 focused Node TypeScript tests, browser smoke syntax and Python compilation. Verified cover title sizes, native border, subtitle, summary, two PDF pages and separate body, invalid inputs and migrated profiles. Added integrated API and browser regressions; full build, actual browser, integrated API and independent visual/UDA acceptance remain pending. Registry v1.24.
- [x] ForgeBridge exact-head CI passed at 914c11ab3fcf8cffb376246b849e7361d6b5f1ed; PR #62 merged at 8673b609049c9eca4a38343b398801005089439d.
- [ ] Independent browser/Word/PDF visual and UDA acceptance.

### DEV-050 — Notes 3 Phase 4A.4.2G: configurable running headers and footers
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev050-running-headers
Depends on: DEV-049 merged.

Implementation: optional repeated corporate logo uses already approved normalized raster (60 x 14 pt maximum); optional shortened reference/revision/status line derives from saved scalar YAML metadata, adds reference to existing metadata allowlist. Native Word headers and page field, bounded PDF margin placement after body completeness check, left/centre/right header alignment and standard split/centre/right footer layouts, optional cover-only running-element suppression with page count preserved. Missing values omitted; PDF advanced running text uses bounded built-in font with fallback for unsupported characters; full values remain in document body. HTML retains static footer. Version-5 browser-local profile migration retains all prior settings and logos; print-preview snapshot invalidated by changes. No user document mutation, schema, permission, dependency, container or deployment changes.

Evidence: notes_app/document_export.py, document_metadata.py, knowledge.py; frontend/src/exportProfiles.ts, exportProfiles.test.ts, ExportDialog.tsx, printPreview.test.ts; frontend/tests/browser-smoke.mjs; tests/test_document_metadata.py, test_export_profiles.py, test_export_graphics.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md. 38 focused Python tests with actual Word/PDF engines and synthetic trees (Flask/Bleach isolated), 32 focused Node TypeScript tests, browser script syntax and Python compilation passed. Verified cover suppression, repeat raster in margin, actual PDF metadata line and footer, native Word header/footer fields and strict profile migration; added integrated API/browser regressions. Full build and actual browser/independent visual/UDA acceptance pending. Registry v1.25.
- [x] ForgeBridge exact-head CI passed at 2cef6c7b114db4674c9b5b25151ce4e1da8b7f3e; PR #63 merged at 8bd8af6d2ffeffef3e90a9172ad5d7b1733d8626.
- [ ] Independent Word/PDF visual and UDA acceptance.

### DEV-051 — Notes 3 Phase 4A.4.2H: private server template library
Status: ⏳ AWAITING ACCEPTANCE
Priority: High
Owner/Agent: ChatGPT
Branch: notes-v3-dev051-server-templates
Depends on: DEV-050 merged.

Implementation: separate version-5 profile snapshot per provisioned private workspace, FK to verified owner; 30 profiles, 2 MiB canonical JSON, actual normalized bounded raster validation, strict allowlisted layout, case-insensitive unique names, no documents or attachment IDs. New owner-only GET/PUT endpoint uses existing proxy/CSRF gate, explicit provisioned scope, structure-write lock and current opaque revision compare/replace. No automatic adoption, sync, default changes or sharing. UI explicit load/select/save/update/delete, merge-copy in both directions with no overwrite and confirmation. Browser-local profile storage remains independent. Additive SQLite table and PostgreSQL schema allowlist, ownership verification, backup ZIP and offline copy validator support. No live database migration, new dependencies, container or deployment changes. Backup/rehearsal required before deployment.

Evidence: notes_app/template_profiles.py, models.py, routes.py, acl.py, workspaces.py, services.py, postgres_schema.py, migrate_postgres.py, knowledge.py; frontend/src/serverTemplates.ts, serverTemplates.test.ts, ExportDialog.tsx, workspace.test.ts; frontend/tests/browser-smoke.mjs; tests/test_template_profiles.py, test_server_templates.py, test_knowledge.py; README.md, TODO.md, RELEASE_NOTES.md. 40 focused Python tests (real logo image validation and actual Word/PDF engines with Flask/Bleach isolated), 33 focused Node TypeScript tests. API regression covers owner gate, legacy denial, stale revision, restart, backup and no note mutation; browser regression mocks verified endpoint. Partial local environment lacks Flask/SQLAlchemy/Markdown and frontend dependencies; integrated API/migration/browser/build and real PostgreSQL/independent UDA acceptance pending. Registry v1.26.
- [x] ForgeBridge exact-head CI passed: 48768c122b8720c6247ec56db9e5ba16c604ba36; merged as e3f78bd9c08c50a7fa0ce7e9644c33717d5227.
- [ ] Independent cross-device, database restore and UDA acceptance.


### DEV-052 — Phase 4A.4.2I — Reusable Markdown document templates
Branch: notes-v3-dev052-document-templates
Depends on: DEV-051 merged.

Home ribbon opens a document-template authoring dialog with four built-in Markdown structures, custom browser-local CRUD, bounded required placeholders, whole-value YAML quoting and exact generated source review. New document creation requires explicit confirmation and the existing unsaved-document guard; existing documents and attachments are not copied or changed. Browser-local storage is scoped to identity and app path, not a security boundary; no automatic server copy, execution, sharing or AI mutation. Custom content templates are separate from export-layout profiles. No database, dependency, container or deployment changes.

Evidence: documentTemplates.ts, DocumentTemplateDialog.tsx, main.tsx, style.css, documentTemplates.test.ts, workspace.test.ts, browser-smoke.mjs, knowledge.py (registry 1.27), test_knowledge.py. 37 focused Node tests passed; full frontend build and browser smoke must run in ForgeBridge. Independent acceptance pending.
- [x] ForgeBridge exact-head CI passed: 009c8084e53ef97cafcc172f3ed35c078604586f; PR #65 merged at 5c2bd38eb5387027ad350209f6ade486f35e3591.
- [ ] Independent acceptance.


### DEV-053 — Phase 4A.4.2J — Private server Markdown content templates
Status: ⏳ AWAITING INDEPENDENT ACCEPTANCE
Branch: notes-v3-dev053-server-document-templates
Depends on: DEV-052 merged.

Implementation: separate private content-template snapshot, verified provisioned owner, strict bounded Markdown validator (20 templates, 40 KiB source, 256 KiB canonical UTF-8 library), revision-bound owner-only GET/PUT with structure lock and explicit confirmation in React; save/update/rename/delete and copy by saving an unused name in other library. No automatic synchronization or overwrite. Content remains separate from export profiles; profile association and AI authoring deferred. Additive SQLite/PG schema, owner verification, offline migration validation, ZIP backup payload. No live migration, new dependency, CI container or deployment change.

Evidence: notes_app/document_templates.py, models.py, routes.py, acl.py, workspaces.py, services.py, postgres_schema.py, migrate_postgres.py, knowledge.py (registry v1.28); frontend/src/DocumentTemplateDialog.tsx, serverDocumentTemplates.ts, serverDocumentTemplates.test.ts, workspace.test.ts, browser-smoke.mjs; tests/test_document_templates.py, test_server_document_templates.py, test_knowledge.py. 38 focused Node tests; validator unit tests with application package isolated; syntax checks. Flask/SQLAlchemy and frontend dependencies absent locally; integrated API, browser, build and PostgreSQL acceptance pending ForgeBridge/independent deployment.
- [x] ForgeBridge exact-head CI passed: b766a67a6cef714f2559c8114a59de2fdef3d1e9; PR #66 merged at f0080db6f8fe4aed17ae129697d68856aca59082.
- [ ] Independent restore and cross-device UDA acceptance.


### DEV-054 — Phase 4A.4.2K — Content template and export profile association
Status: ⏳ AWAITING CI / ACCEPTANCE
Branch: notes-v3-dev054-template-export-profile
Depends on: DEV-053 merged.

Implementation: bounded optional source-controlled exportprofile scalar stores exact browser/server named profile (not settings/logo), survives template copy, document creation, revisions and backups without a schema migration. Browser and owner-only server library selections remain separate. Strict front-matter editing rejects unsupported or duplicate fields; generated source rechecks reference preservation. Backend derives an optional reference only from valid saved Markdown and excludes it from the visual metadata property table. Formatted export and Print layout explicitly apply current settings after confirmation; no automatic profile replacement, default change, cross-scope fallback, library mutation or quick-export change. Missing/renamed profiles remain unresolved; user can choose another. AI authoring and sharing remain deferred.

Evidence: frontend/src/templateExportProfile.ts, templateExportProfile.test.ts, documentTemplates.ts, DocumentTemplateDialog.tsx, ExportDialog.tsx, workspace.ts, workspace.test.ts; frontend/tests/browser-smoke.mjs, notes_app/document_metadata.py, services.py, knowledge.py (registry 1.29), tests/test_document_metadata.py, test_v3_workspace.py, test_knowledge.py. 41 focused Node tests, five Python metadata unit tests using isolated package, Python compilation and browser script syntax passed. Added API saved-source regression and browser browser/server association/explicit-apply fixture. Local environment lacks full backend/frontend dependencies; ForgeBridge integrated suite and independent UDA visual acceptance pending.
- [ ] ForgeBridge exact-head CI.
- [ ] Independent acceptance.
